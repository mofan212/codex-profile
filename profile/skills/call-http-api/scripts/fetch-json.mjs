import { request as httpRequest, STATUS_CODES, validateHeaderValue } from "node:http";
import { request as httpsRequest } from "node:https";
import { text as readText } from "node:stream/consumers";
import { pipeline } from "node:stream/promises";
import { pathToFileURL } from "node:url";
import { createBrotliDecompress, createUnzip } from "node:zlib";

function invalid(envVar, code) {
  throw Object.assign(new Error(envVar + ": " + code), { code, envVar, requestState: "not-started" });
}

const credentials = new WeakMap();
const credentialName = /(?:cookie|token|secret(?:[-_ ]?key)?|password|passwd|authorization|api[-_ ]?key|session[-_ ]?id|signature|\b(?:sid|sig))/i;
const sensitive = new RegExp(credentialName.source + "$", "i");
const assignment = new RegExp(credentialName.source + `["']?\\s*[:=]`, "i");

function decoded(text) {
  try { return decodeURIComponent(text); } catch { return text; }
}

function remember(secrets, key, value) {
  if (!sensitive.test(key) || /^has[-_ ]?(token|password)$/i.test(key)) return;
  if (typeof value !== "string" && typeof value !== "number") return;
  const text = decoded(String(value)).trim();
  if (text) secrets.push(text.replace(/^(Bearer|Basic)\s+/i, ""));
}

function containsCredential(value, secrets) {
  if (typeof value !== "string") return typeof value === "number" && secrets.includes(String(value));
  const text = decoded(value);
  if (assignment.test(text) || /[?&#]key=|\b(?:Bearer|Basic)\s+\S|https?:\/\/[^/\s]+@/i.test(text)) return true;
  return secrets.some(secret => /^[a-z0-9]{1,3}$/i.test(secret)
    ? text.split(/[^a-z0-9]+/i).includes(secret)
    : text.includes(secret) || value.includes(secret));
}

function largeNumber(value) {
  return typeof value === "number" && Math.abs(value) > Number.MAX_SAFE_INTEGER;
}

function parseJson(text, envVar, secrets) {
  try {
    let needsSource = false;
    const result = JSON.parse(text, (key, value, context) => {
      if (largeNumber(value)) value = context?.source;
      if (value === undefined) needsSource = true;
      if (secrets) remember(secrets, key, value);
      return value;
    });
    if (!needsSource) return result;
    // 旧版 Node 无数字原文，只在已验证的 JSON 中替换引号外的大数。
    return parseJson(text.replace(/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
      token => largeNumber(Number(token)) ? JSON.stringify(token) : token), envVar, secrets);
  } catch (error) {
    if (envVar) invalid(envVar, "INVALID_JSON_ENV");
    if (!(error instanceof SyntaxError)) throw error;
  }
}

function selectField(value, field, secrets) {
  for (const key of field.split(".")) {
    if (value === null || typeof value !== "object" || !Object.hasOwn(value, key)) return;
    if (sensitive.test(decoded(key))) return "<redacted>";
    value = value[key];
  }
  if (value !== null && typeof value === "object") return "<omitted>";
  return containsCredential(value, secrets) ? "<redacted>" : value;
}

function validFields(fields) {
  if (fields === undefined) return true;
  if (!Array.isArray(fields) || fields.length === 0) return false;
  for (const field of fields) {
    if (typeof field !== "string" || field.split(".").some(part => !part.trim())) return false;
  }
  return true;
}

function parseFields(text) {
  if (!text) return;
  let fields;
  try {
    // 路径必须原本就是字符串，不能把长整数自动转成合法路径。
    fields = JSON.parse(text);
  } catch {
    invalid("RESPONSE_FIELDS", "INVALID_JSON_ENV");
  }
  if (!validFields(fields)) invalid("RESPONSE_FIELDS", "INVALID_FIELDS");
  return fields;
}

export function summarizeResult(result, fields) {
  if (!validFields(fields)) throw Object.assign(new TypeError("fields: INVALID_FIELDS"), { code: "INVALID_FIELDS" });
  const { httpStatus } = result;
  const status = { httpStatus, httpStatusText: STATUS_CODES[httpStatus] ?? "" };
  if (result.nonJson) return { ...status, response: result.response };
  if (fields === undefined) return { ...status, response: { type: "json" } };

  const secrets = credentials.get(result) ?? [];
  const summary = { ...status, response: Object.create(null), missingFields: [] };
  let remaining = 8192 - JSON.stringify({ ...summary, truncated: true }).length;
  for (const field of fields) {
    const hidden = containsCredential(field, secrets);
    const key = hidden ? "<redacted>" : field;
    const value = hidden ? undefined : selectField(result.response, field, secrets);
    const length = JSON.stringify(value === undefined ? key : { [key]: value }).length + 1;
    if (length > remaining) {
      summary.truncated = true;
      continue;
    }
    remaining -= length;
    if (value === undefined) summary.missingFields.push(key);
    else summary.response[key] = value;
  }
  if (!summary.missingFields.length) delete summary.missingFields;
  return summary;
}

function buildHeaders(extra, cookie, body, method) {
  if (!extra || typeof extra !== "object" || Array.isArray(extra)) invalid("REQUEST_HEADERS", "INVALID_JSON_ENV");
  const headers = new Headers({ accept: "application/json, text/plain, */*" });
  if (body) headers.set("content-type", "application/json;charset=UTF-8");
  const entries = Object.entries(extra);
  if (cookie) entries.push(["cookie", cookie, true]);
  for (const [key, value, fromCookie] of entries) {
    const scalar = typeof value === "string" || typeof value === "boolean" || Number.isFinite(value);
    if (!scalar || largeNumber(value) || /^(expect|upgrade)$/i.test(key)) invalid("REQUEST_HEADERS", "INVALID_HEADERS");
    try {
      validateHeaderValue(key, value);
      headers.set(key, value);
    } catch {
      if (fromCookie) invalid("REQUEST_COOKIE", "INVALID_COOKIE");
      invalid("REQUEST_HEADERS", "INVALID_HEADERS");
    }
  }
  headers.delete("transfer-encoding");
  if (method === "GET" || method === "HEAD") headers.delete("content-length");
  else headers.set("content-length", String(Buffer.byteLength(body ?? "")));
  return headers;
}

function readBody(res, method) {
  if (method === "HEAD" || [204, 304].includes(res.statusCode)) return readText(res);
  const encoding = res.headers["content-encoding"]?.toLowerCase();
  if (encoding === "br") return pipeline(res, createBrotliDecompress(), readText);
  if (encoding === "gzip" || encoding === "deflate") return pipeline(res, createUnzip(), readText);
  return readText(res);
}

export async function requestJson({ url, method, headers = {}, cookie, body, timeoutMs = 30000 }) {
  if (!url) invalid("REQUEST_URL", "MISSING_REQUEST_URL");
  let target;
  try { target = new URL(url); } catch { invalid("REQUEST_URL", "INVALID_URL"); }
  if (!/^https?:$/.test(target.protocol) || target.username || target.password) invalid("REQUEST_URL", "INVALID_URL");
  if (typeof method !== "string" || !method.trim()) invalid("REQUEST_METHOD", "MISSING_REQUEST_METHOD");
  method = method.trim();
  if (!/^[a-z0-9!#$%&'*+.^_`|~-]+$/i.test(method) || /^(CONNECT|TRACE|TRACK)$/i.test(method)) {
    invalid("REQUEST_METHOD", "INVALID_METHOD");
  }
  if (!/^\d+$/.test(timeoutMs) || timeoutMs <= 0 || timeoutMs > 2147483647) invalid("REQUEST_TIMEOUT_MS", "INVALID_TIMEOUT");
  method = method.toUpperCase();
  const secrets = [];
  if (body !== undefined) {
    if (method === "GET" || method === "HEAD") invalid("REQUEST_BODY", "BODY_NOT_ALLOWED");
    if (typeof body !== "string") invalid("REQUEST_BODY", "INVALID_JSON_ENV");
    parseJson(body, "REQUEST_BODY", secrets);
  }
  const requestHeaders = buildHeaders(headers, cookie, body, method);
  for (const [key, value] of target.searchParams) remember(secrets, /^key$/i.test(key) ? "apiKey" : key, value);
  for (const [key, value] of requestHeaders) remember(secrets, key, value);
  const cookies = requestHeaders.get("cookie") ?? "";
  for (const [, name, value] of cookies.matchAll(/(?:^|;)\s*([^;=]+)=([^;]+)/g)) {
    if (value.length > 3 || sensitive.test(name)) remember(secrets, "cookie", value);
  }

  const request = target.protocol === "https:" ? httpsRequest : httpRequest;
  const signal = AbortSignal.timeout(Number(timeoutMs));
  let res;
  try {
    // 只读首次响应，不跟随重定向，也不在收到 421 后重发。
    res = await new Promise((resolve, reject) => {
      const options = { method, headers: Object.fromEntries(requestHeaders), signal };
      request(target, options, resolve).on("error", reject).end(body);
    });
    const text = await readBody(res, method);
    const response = parseJson(text);
    const result = { httpStatus: res.statusCode, httpStatusText: res.statusMessage, response };
    if (response === undefined) return { ...result, nonJson: true, response: { type: "non-json", length: text.length } };
    credentials.set(result, secrets);
    return result;
  } catch (error) {
    throw Object.assign(new Error(signal.aborted ? "Request timed out" : "HTTP request failed"), {
      code: signal.aborted ? "REQUEST_TIMEOUT" : "REQUEST_FAILED", cause: error.code,
      requestState: res ? "response-received" : "attempted", httpStatus: res?.statusCode, targetHost: target.host,
    });
  }
}

if (import.meta.main ?? (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)) {
  const env = process.env;
  try {
    const fields = parseFields(env.RESPONSE_FIELDS);
    const result = await requestJson({
      url: env.REQUEST_URL, method: env.REQUEST_METHOD, cookie: env.REQUEST_COOKIE,
      headers: parseJson(env.REQUEST_HEADERS || "{}", "REQUEST_HEADERS"),
      body: env.REQUEST_BODY || undefined, timeoutMs: env.REQUEST_TIMEOUT_MS,
    });
    console.log(JSON.stringify(summarizeResult(result, fields)));
  } catch (error) {
    const details = error.requestState ? { ...error, error: error.message } : { code: "REQUEST_FAILED" };
    console.error(JSON.stringify({ status: "error", ...details }));
    process.exitCode = 1;
  }
}
