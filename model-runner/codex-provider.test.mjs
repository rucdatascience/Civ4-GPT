import { deepStrictEqual, equal, match, throws } from 'node:assert/strict';
import { test } from 'node:test';
import { codexInvocation, decodeCodexActions, isGameModelEvent, maxCalls, windowsCodexPaths } from './codex-provider.mjs';

test('uses a read-only ephemeral ChatGPT invocation with external tools disabled', () => {
  const args = codexInvocation('temporary folder', 'separate schema file');
  for (const flag of ['--ignore-user-config', '--ignore-rules', '--strict-config', '--ephemeral', '--json']) {
    equal(args.includes(flag), true, flag);
  }
  const next = (flag) => args[args.indexOf(flag) + 1];
  equal(next('-a'), 'never');
  equal(next('--sandbox'), 'read-only');
  equal(next('--cd'), 'temporary folder');
  equal(next('--output-schema'), 'separate schema file');
  equal(args.at(-1), '-');
  equal(args.includes('--model'), false);
  equal(args.includes('--enable'), false);
  equal(args.includes('--no-subagents'), true);
  equal(args.includes('multi_agent'), false);
  equal(args[args.indexOf('model_reasoning_effort="medium"') - 1], '-c');
  equal(args[args.indexOf('fast_mode') - 1], '--disable');
  for (const setting of ['forced_login_method="chatgpt"', 'web_search="disabled"', 'mcp_servers={}', 'history.persistence="none"']) {
    equal(args[args.indexOf(setting) - 1], '-c', setting);
  }
  for (const feature of ['shell_tool', 'shell_snapshot', 'unified_exec', 'apps', 'plugins', 'remote_plugin', 'hooks', 'browser_use', 'computer_use']) {
    equal(args[args.indexOf(feature) - 1], '--disable', feature);
  }
  deepStrictEqual(codexInvocation('temporary folder', 'schema', 'gpt-test').slice(-3), ['--model', 'gpt-test', '-']);
});

test('accepts Ultra collaboration events while rejecting external tools', () => {
  equal(isGameModelEvent({ type: 'tool_call', tool: 'collaborationspawn_agent' }), true);
  equal(isGameModelEvent({ type: 'collab_tool_call', tool: 'wait' }), true);
  equal(isGameModelEvent({ type: 'sub_agent_activity' }), true);
  equal(isGameModelEvent({ type: 'command_execution' }), false);
  equal(isGameModelEvent({ type: 'tool_call', tool: 'shell' }), false);
  equal(isGameModelEvent({ type: 'mcp_tool_call' }), false);
});

test('converts structured orders to the model runner protocol', () => {
  const { output } = decodeCodexActions(JSON.stringify({ actions: [
    { name: 'tile', args: { x: 4, y: 2 } },
    { name: 'ready', args: {} },
  ] }));
  deepStrictEqual(output.map(({ type, name, arguments: args }) => [type, name, JSON.parse(args)]), [
    ['function_call', 'tile', { x: 4, y: 2 }],
    ['function_call', 'ready', {}],
  ]);
  match(output[0].call_id, /^codex-[a-f0-9-]+$/);
  equal(output[0].call_id === output[1].call_id, false);
});

test('rejects invalid commands, malformed JSON and orders after ready', () => {
  throws(() => decodeCodexActions('plain text'), /malformed/);
  throws(() => decodeCodexActions('{"actions":[{"name":"shell","args":{}}]}'), /unavailable/);
  throws(() => decodeCodexActions('{"actions":[{"name":"tile","args":{"x":"4","y":2}}]}'), /invalid arguments/);
  throws(() => decodeCodexActions('{"actions":[{"name":"ready","args":{}},{"name":"status","args":{}}]}'), /before its final order/);
  throws(() => decodeCodexActions(JSON.stringify({ actions: Array(maxCalls+1).fill({ name: 'status', args: {} }) })), /invalid game order list/);
});

test('Fast and an explicit model are optional, and single turns use portable reasoning levels', () => {
  for (const [effort, expected] of [['low', 'low'], ['medium', 'medium'], ['ultra', 'high']]) {
    const args = codexInvocation('tmp', 'schema', 'gpt-test', effort, true);
    for (const item of ['--no-subagents', 'gpt-test', 'service_tier="fast"', `model_reasoning_effort="${expected}"`]) {
      equal(args.includes(item), true);
    }
  }
  throws(() => codexInvocation('tmp', 'schema', undefined, 'other'), /Invalid reasoning/);
});

test('finds native Windows CLI locations from Desktop, PATH and npm without needing shims', () => {
  const paths = windowsCodexPaths({
    PATH: 'relative;"D:\\Tool Bin";D:\\Npm', APPDATA: 'E:\\Profile Data', npm_config_prefix: 'F:\\Custom',
  }, 'arm64', ['G:\\Desktop App', 'relative']);
  deepStrictEqual(paths.slice(0, 3), [
    'G:\\Desktop App\\app\\resources\\codex.exe', 'D:\\Tool Bin\\codex.exe', 'D:\\Npm\\codex.exe',
  ]);
  for (const prefix of ['E:\\Profile Data\\npm', 'F:\\Custom', 'D:\\Npm']) {
    equal(paths.includes(prefix + '\\node_modules\\@openai\\codex-win32-arm64\\vendor\\aarch64-pc-windows-msvc\\bin\\codex.exe'), true);
  }
});
