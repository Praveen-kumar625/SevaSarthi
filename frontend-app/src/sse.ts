// Pure SSE line parser, kept separate so it can be unit-tested.
// Returns the text piece carried by one `data:` line, or '' for
// keep-alives, [DONE], malformed JSON and non-data lines.
export function parseSseLine(line: string): string {
  const trimmed = line.trim();
  if (!trimmed.startsWith('data:')) return '';
  const data = trimmed.slice(5).trim();
  if (!data || data === '[DONE]') return '';
  try {
    const parsed = JSON.parse(data) as {
      choices?: { delta?: { content?: unknown } }[];
    };
    const piece = parsed.choices?.[0]?.delta?.content;
    return typeof piece === 'string' ? piece : '';
  } catch {
    return '';
  }
}

// Split a streamed buffer into complete lines plus the partial tail.
export function splitSseBuffer(buffer: string): { lines: string[]; rest: string } {
  const parts = buffer.split('\n');
  const rest = parts.pop() ?? '';
  return { lines: parts, rest };
}
