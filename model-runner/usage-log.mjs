import { appendFileSync } from 'node:fs';
import { join } from 'node:path';

const counters = ['inputTokens', 'cachedInputTokens', 'outputTokens', 'reasoningOutputTokens', 'totalTokens'];
const validCount = (value) => Number.isSafeInteger(value) && value >= 0;

export function createUsageLog(bridgeDir, onWarning = console.warn) {
  let warningSent = false;
  return (record) => {
    try {
      const { player, turn, usage, diplomacy, rotated } = record ?? {};
      if (!validCount(player) || !validCount(turn) || !usage) return;
      const observed = {};
      for (const key of counters) {
        const value = usage[key];
        if (validCount(value)) observed[key] = value;
      }
      if (!Object.keys(observed).length) return;
      // Cached input and reasoning output are already included in the main counters.
      const row = { timestamp: new Date().toISOString(), player, turn, ...observed };
      if (typeof diplomacy === 'boolean') row.diplomacy = diplomacy;
      if (typeof rotated === 'boolean') row.rotated = rotated;
      appendFileSync(join(bridgeDir, 'token-usage.jsonl'), `${JSON.stringify(row)}\n`, {
        encoding: 'utf8', mode: 0o600, flush: true,
      });
      warningSent = false;
    } catch {
      if (warningSent) return;
      warningSent = true;
      try {
        onWarning('CIVAI could not write the local token usage log.');
      } catch {
        // A logging failure must not interrupt a game turn.
      }
    }
  };
}
