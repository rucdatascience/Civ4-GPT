// Local, append-only research trace. This module never uploads a game.
// The public project supplies the game prompts. Provider internals, private
// reasoning, server IDs, authentication and raw diagnostics are out of scope.
import { randomUUID } from 'node:crypto';
import { appendFileSync, closeSync, fstatSync, lstatSync, mkdirSync, openSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { negotiationSchema } from './diplomacy.mjs';
import { gameTools } from './game-tools.mjs';
import { CONTEXT_LIMIT, HISTORY_TURNS, REFRESH_TURNS } from './campaign-memory.mjs';

function counts(usage) {
  if (!usage) return null;
  const fields = {
    input_tokens: usage.inputTokens ?? usage.input_tokens,
    cached_input_tokens: usage.cachedInputTokens ?? usage.cached_input_tokens ?? usage.input_tokens_details?.cached_tokens,
    output_tokens: usage.outputTokens ?? usage.output_tokens,
    reasoning_output_tokens: usage.reasoningOutputTokens ?? usage.reasoning_output_tokens ?? usage.output_tokens_details?.reasoning_tokens,
    total_tokens: usage.totalTokens ?? usage.total_tokens,
  };
  const valid = Object.entries(fields).filter(([,v]) => Number.isSafeInteger(v) && v >= 0);
  return valid.length ? Object.fromEntries(valid) : null;
}

// Never serialize raw Responses items. In particular, a continuation may
// contain encrypted reasoning alongside ordinary calls and their results.
function visibleItems(items) {
  const result = [];
  for (const item of items ?? []) {
    if (item?.role === 'user' && typeof item.content === 'string') {
      result.push({ role:'user', content:item.content });
    } else if (item?.type === 'function_call') {
      result.push({ type:item.type, name:item.name, call_id:item.call_id, arguments:item.arguments });
    } else if (item?.type === 'function_call_output') {
      result.push({ type:item.type, call_id:item.call_id, output:item.output });
    } else if (item?.type === 'message' && item.role === 'assistant' && Array.isArray(item.content)) {
      const content = item.content.filter(p => p.type === 'output_text').map(p => p.text);
      if (content.length) result.push({ role:'assistant', content });
    }
  }
  return result;
}

function failure(error) {
  const message = String(error?.message ?? '');
  if (/stale|inactive/i.test(message)) return 'stale';
  if (/timed out|timeout/i.test(message)) return 'timeout';
  if (/invalid|unavailable game order|malformed/i.test(message)) return 'invalid';
  if (/quota|usage limit/i.test(message)) return 'quota';
  return 'failed';
}

// Defense in depth for accidentally pasted secrets. Free-form game chat,
// names, diplomacy and hidden game state still need review before sharing.
function scrub(key, value) {
  if (/^(authorization|api[_-]?key|access_token|refresh_token|password|credentials|encrypted_content|thread_id|account_id|environment|env|reasoning)$/i.test(key)) return undefined;
  if (typeof value !== 'string') return value;
  return value.replace(/\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{20,}|Bearer\s+[A-Za-z0-9_.-]{8,})/gi,'[redacted]')
    .replace(/\b(?:OPENAI_API_KEY|OPENAI_ORG_ID|GITHUB_TOKEN)\s*=\s*\S+/gi,'[redacted]')
    .replace(/\b[A-Z]:\\+Users\\+[^"\\/\s]+/gi,'[local-profile]');
}

export function createResearchLog(bridge, { instructions, provider, fast = false, actionSchema,
  enabled = process.env.CIVAI_RESEARCH !== '0', warn = console.warn } = {}) {
  if (!enabled) return;
  const root = basename(bridge).toLowerCase() === 'bridge' ? dirname(bridge) : bridge;
  const folder = join(root, 'research');
  const path = join(folder, 'gpt.jsonl');
  const run_id = randomUUID();
  let fd, seq = 0, previous, warned = false;
  function close() {
    if (fd === undefined) return;
    try { closeSync(fd); } catch {}
    fd = undefined;
  }
  function unavailable() {
    close();
    if (warned) return;
    warned = true;
    try { warn('CIVAI research capture unavailable. This local record may be incomplete.'); } catch {}
  }
  try {
    mkdirSync(folder, {recursive:true, mode:0o700});
    const dir = lstatSync(folder);
    const prior = lstatSync(path, {throwIfNoEntry:false});
    if (!dir.isDirectory() || dir.isSymbolicLink() ||
        (prior && (!prior.isFile() || prior.isSymbolicLink() || prior.nlink !== 1))) {
      throw new Error('Unexpected trace destination.');
    }
    fd = openSync(path, 'a', 0o600);
    const stat = fstatSync(fd);
    if (!stat.isFile() || stat.nlink !== 1) throw new Error('Unexpected trace destination.');
  } catch {
    unavailable();
    return;
  }

  // Each write is a complete line. A fresh run_id keeps restart sequences
  // distinct even if the saved game rewinds to precisely the same turn.
  function emit(kind, fields, actor = 'controller') {
    if (fd === undefined) return;
    try {
      const row = {schema_version:1, timestamp:new Date().toISOString(), run_id, seq:++seq, kind, actor, ...fields};
      appendFileSync(fd, JSON.stringify(row,scrub)+'\n');
      return seq;
    } catch { unavailable(); }
  }
  emit('harness', {provider, fast_requested:fast, instructions, schemas:{
    codex_orders:actionSchema, diplomacy:negotiationSchema, api_tools:gameTools,
  }, memory:{history_turns:HISTORY_TURNS, refresh_turns:REFRESH_TURNS, context_limit:CONTEXT_LIMIT}});

  function world(state, reset) {
    if (fd === undefined) return;
    try {
      const {turn, year, world_revision, game_ready, selection_ready, engine_ready, human_eliminated} = state;
      const seats = (state.seats ?? []).map(({player,civ_id,leader_id,controlled,delegated,control_revision}) =>
        ({player,civ_id,leader_id,controlled,delegated,control_revision}));
      const view = {turn,year,world_revision,game_ready,selection_ready,engine_ready,human_eliminated,seats};
      const signature = JSON.stringify(view);
      if (signature === previous) return;
      previous = signature;
      emit('world', view);
      if (reset) emit('session_reset',{turn,world_revision,reason:reset});
    } catch { unavailable(); }
  }
  function job(state, role, ticket) {
    const {turn,world_revision} = state;
    const {player,civ_id,leader_id,delegated,control_revision} = role;
    const context = {player,turn,world_revision,civ_id,leader_id,delegated,control_revision,mode:ticket ? 'diplomacy':'turn',ticket};
    context.job_id = emit('job_start',context);
    let request = 0;
    const record = (kind, fields, actor) => emit(kind, {...context,...fields},actor);
    // Track intent separately from dispatch and acknowledgement. A timeout
    // leaves the result unknown, even if it was the very last order of a run.
    return {
      async decide(provider, model, input, options) {
        const request_id = ++request;
        const start = Date.now();
        let usage = null;
        const trace = {
          request({backend, text, effort, timeout_ms, max_output_tokens, session, session_request,
            history_chars, policy, rotated, selected_model, service_tier}) {
            try {
              record('model_request', {request_id, backend, model: selected_model ?? model ?? null,
                requested_effort:options.reasoningEffort, effort, service_tier, timeout_ms, max_output_tokens,
                session, session_request, rotated, history_chars, policy, prompt:text,
                input:backend === 'openai-api' ? visibleItems(input) : undefined,
                schema:ticket ? 'diplomacy' : backend === 'openai-api' ? 'api_tools' : 'codex_orders'});
            } catch { unavailable(); }
          },
          recovery(status) {
            if (status === 'retained' || status === 'discarded') record('session_recovery',{request_id,status});
          },
          usage(u) { try { usage = counts(u); } catch { unavailable(); } },
        };
        try {
          const result = await provider(model,input,{...options,trace});
          try {
            const d = result.negotiation;
            const negotiation = d ? {decision:d.decision,text:d.text,gpt_gives:d.gpt_gives,human_gives:d.human_gives} : undefined;
            record('model_response', {request_id, elapsed_ms:Date.now()-start, usage:usage ?? counts(result.usage),
              output:visibleItems(result.output), negotiation}, 'gpt');
          } catch { unavailable(); }
          return result;
        } catch (e) {
          record('model_error', {request_id, elapsed_ms:Date.now()-start, usage, reason:failure(e)});
          throw e;
        }
      },
      mailbox(exchange) {
        return async (command,args,player,turn,revision,call_id) => {
          const fields = {command, request_id:request || null, call_id};
          let tool_id;
          const sent = mailbox_id => {
            fields.mailbox_id = mailbox_id;
            tool_id = record('tool_request',{...fields,args});
          };
          try {
            const result = await exchange(command,args,player,turn,revision,sent);
            record('tool_result',{...fields,tool_id,ok:true,result});
            return result;
          } catch (e) {
            record('tool_result',{...fields,tool_id,ok:false,reason:failure(e)});
            throw e;
          }
        };
      },
      budget({total,opening,followUp},parallel_limit) {
        record('turn_budget',{total_ms:total,opening_ms:opening,follow_up_ms:followUp,parallel_limit});
      },
      outcome(confirmed_orders,limited,retried) {
        record('turn_outcome',{confirmed_orders,limited,retried});
      },
      disposition(call,outcome) {
        record('order_result',{request_id:request,call_id:call.call_id,command:call.name,outcome});
      },
      finish(error) {
        record('job_end',{ok:!error,requests:request,reason:error ? failure(error) : undefined});
      }
    };
  }
  return {world,job,close() { emit('session_end',{}); close(); }};
}
