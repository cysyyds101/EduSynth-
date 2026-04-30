const LLM_API_URL = "http://localhost:11434/v1/chat/completions";
const LLM_PROMPT = "提取这个文本块中的关键实体和摘要，以 JSON 格式输出。";
const SYSTEM_PROMPT =
  "You are a data extractor. Output ONLY valid JSON. No markdown, no explanations.";
const MAX_CONCURRENCY = 4;
const MAX_RETRY = 1;

export interface ParsedChunk {
  chunkIndex: number;
  chunkText: string;
  summary: string;
  entities: string[];
  data: Record<string, unknown>;
}

export interface AggregatedReport {
  chunkCount: number;
  entities: string[];
  summary: string;
  chunks: ParsedChunk[];
}

const splitLongUnit = (text: string, chunkSize: number): string[] => {
  const units = text
    .split(/(?<=[。！？.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (units.length <= 1) {
    const out: string[] = [];
    for (let i = 0; i < text.length; i += chunkSize) out.push(text.slice(i, i + chunkSize).trim());
    return out.filter(Boolean);
  }
  const out: string[] = [];
  let current = "";
  for (const unit of units) {
    if (!current) {
      current = unit;
      continue;
    }
    if (current.length + 1 + unit.length <= chunkSize) {
      current = `${current} ${unit}`;
      continue;
    }
    out.push(current);
    current = unit;
  }
  if (current) out.push(current);
  return out;
};

export const splitText = (text: string, chunkSize: number): string[] => {
  const normalized = text.replace(/\r\n/g, "\n").trim();
  if (!normalized) return [];
  if (chunkSize <= 0) return [normalized];

  const paragraphs = normalized
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  let current = "";

  const append = (part: string) => {
    if (!part) return;
    if (!current) {
      current = part;
      return;
    }
    if (current.length + 2 + part.length <= chunkSize) {
      current = `${current}\n\n${part}`;
      return;
    }
    chunks.push(current);
    current = part;
  };

  for (const paragraph of paragraphs) {
    if (paragraph.length <= chunkSize) {
      append(paragraph);
      continue;
    }
    const subParts = splitLongUnit(paragraph, chunkSize);
    for (const part of subParts) append(part);
  }

  if (current) chunks.push(current);
  return chunks;
};

const toObject = (input: unknown): Record<string, unknown> => {
  if (!input || typeof input !== "object" || Array.isArray(input)) return {};
  return input as Record<string, unknown>;
};

const toStringArray = (value: unknown): string[] => {
  if (Array.isArray(value)) return value.map((v) => String(v)).filter(Boolean);
  if (typeof value === "string") return value.split(/[，,、\n]/).map((s) => s.trim()).filter(Boolean);
  return [];
};

const extractJsonText = (content: string): string => {
  const cleaned = content
    .trim()
    .replace(/^```json\s*/i, "")
    .replace(/^```\s*/i, "")
    .replace(/\s*```$/i, "");

  const starts = [cleaned.indexOf("{"), cleaned.indexOf("[")].filter((n) => n >= 0);
  if (starts.length === 0) return cleaned;
  const start = Math.min(...starts);
  const open = cleaned[start];
  const close = open === "{" ? "}" : "]";
  const end = cleaned.lastIndexOf(close);
  if (end <= start) return cleaned;
  return cleaned.slice(start, end + 1);
};

const parseChunkContent = (
  content: string
): { summary: string; entities: string[]; data: Record<string, unknown> } => {
  const jsonText = extractJsonText(content);
  let parsed: unknown;
  try {
    parsed = JSON.parse(jsonText);
  } catch {
    parsed = { summary: content.trim(), entities: [] as string[] };
  }

  const obj = toObject(parsed);
  const summary = String(obj.summary ?? obj.abstract ?? obj.brief ?? "").trim();
  const entities = toStringArray(obj.entities ?? obj.key_entities ?? obj.keywords);
  return { summary, entities, data: obj };
};

const callLLM = async (chunkText: string): Promise<string> => {
  const response = await fetch(LLM_API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      model: "qwen2.5",
      messages: [
        { role: "system", content: SYSTEM_PROMPT },
        { role: "user", content: `${LLM_PROMPT}\n\n${chunkText}` },
      ],
      temperature: 0.1,
      max_tokens: 500,
    }),
  });

  if (!response.ok) throw new Error(`LLM request failed: ${response.status}`);
  const payload = (await response.json()) as {
    choices?: Array<{ message?: { content?: string } }>;
  };
  const content = payload.choices?.[0]?.message?.content;
  if (!content) throw new Error("LLM response missing content");
  return content;
};

const parseChunkWithRetry = async (chunkText: string, chunkIndex: number): Promise<ParsedChunk> => {
  let attempt = 0;
  let lastError: unknown;
  while (attempt <= MAX_RETRY) {
    try {
      const content = await callLLM(chunkText);
      const parsed = parseChunkContent(content);
      return {
        chunkIndex,
        chunkText,
        summary: parsed.summary,
        entities: parsed.entities,
        data: parsed.data,
      };
    } catch (error) {
      lastError = error;
      attempt += 1;
      if (attempt > MAX_RETRY) break;
    }
  }
  throw lastError instanceof Error ? lastError : new Error("Chunk parse failed");
};

const runWithConcurrency = async <T, R>(
  items: T[],
  limit: number,
  worker: (item: T, index: number) => Promise<R>
): Promise<R[]> => {
  const results: R[] = new Array(items.length);
  let cursor = 0;

  const runner = async () => {
    while (true) {
      const current = cursor;
      cursor += 1;
      if (current >= items.length) return;
      results[current] = await worker(items[current], current);
    }
  };

  const count = Math.min(limit, items.length);
  await Promise.all(Array.from({ length: count }, () => runner()));
  return results;
};

export const processDocumentParallel = async (text: string): Promise<AggregatedReport> => {
  const chunks = splitText(text, 1200);
  if (chunks.length === 0) return { chunkCount: 0, entities: [], summary: "", chunks: [] };

  const parsedChunks = await runWithConcurrency(chunks, MAX_CONCURRENCY, (chunk, index) =>
    parseChunkWithRetry(chunk, index)
  );

  const entitySet = new Set<string>();
  const summaries: string[] = [];

  for (const chunk of parsedChunks) {
    for (const entity of chunk.entities) {
      const key = entity.trim();
      if (key) entitySet.add(key);
    }
    if (chunk.summary) summaries.push(chunk.summary);
  }

  return {
    chunkCount: parsedChunks.length,
    entities: Array.from(entitySet),
    summary: summaries.join("\n"),
    chunks: parsedChunks,
  };
};

