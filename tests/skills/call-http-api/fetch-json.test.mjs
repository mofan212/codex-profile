import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createServer } from "node:http";
import { text } from "node:stream/consumers";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { brotliCompressSync, deflateSync, gzipSync } from "node:zlib";
import { requestJson, summarizeResult } from "../../../profile/skills/call-http-api/scripts/fetch-json.mjs";

const script = fileURLToPath(new URL("../../../profile/skills/call-http-api/scripts/fetch-json.mjs", import.meta.url));
const secret = "DUMMY_CREDENTIAL_47";

async function serve(t, handler) {
  const server = createServer(handler);
  await new Promise((resolve, reject) => server.once("error", reject).listen(0, "127.0.0.1", resolve));
  t.after(() => {
    server.close();
    server.closeAllConnections();
  });
  return "http://127.0.0.1:" + server.address().port;
}

async function cli(env) {
  try {
    const { stdout, stderr } = await promisify(execFile)(process.execPath, [script], { env, encoding: "utf8" });
    assert.equal(stderr, "");
    return JSON.parse(stdout);
  } catch (error) {
    if (error.code !== 1 || error.stdout !== "") throw error;
    return JSON.parse(error.stderr);
  }
}

test("原样发送 JSON，保留请求头和响应中的长整数，专用 Cookie 优先", async t => {
  const body = '{ "id": 9007199254740993, "items": [-9223372036854775808, 3, "示例"] }';
  const url = await serve(t, async (req, res) => {
    assert.equal(await text(req), body);
    assert.equal(req.headers["content-length"], String(Buffer.byteLength(body)));
    assert.equal(req.headers["content-type"], "application/problem+json");
    assert.equal(req.headers.accept, "application/json");
    assert.equal(req.headers.cookie, "new=2");
    assert.equal(req.headers["x-id"], "9223372036854775807");
    res.end(body);
  });
  const result = await cli({
    REQUEST_URL: url, REQUEST_METHOD: "POST", REQUEST_BODY: body, REQUEST_COOKIE: "new=2",
    REQUEST_HEADERS: '{"Accept":"application/json","Content-Type":"application/problem+json","Cookie":"old=1","X-ID":9223372036854775807}',
    RESPONSE_FIELDS: '["id","items.0","items.1","items.2"]',
  });
  assert.deepEqual(result.response, {
    id: "9007199254740993", "items.0": "-9223372036854775808", "items.1": 3, "items.2": "示例",
  });
});

test("模块请求头保留字符串 ID，拒绝不安全的数值且不重复发送", async t => {
  const id = "9223372036854775807";
  const received = [];
  const url = await serve(t, (req, res) => {
    received.push(req.headers["x-id"]);
    res.end('{"code":0}');
  });
  const call = value => requestJson({ url, method: "GET", headers: { "X-ID": value } });
  await assert.rejects(call(Number(id)), { code: "INVALID_HEADERS", requestState: "not-started" });
  const result = await call(id);
  assert.throws(() => summarizeResult(result, []), { code: "INVALID_FIELDS" });
  assert.equal(summarizeResult(result, ["code"]).response.code, 0);
  assert.deepEqual(received, [id]);
});

test("旧运行时也保留长整数，不改写字符串内的数字和小数", async t => {
  const url = await serve(t, (_, res) => res.end('{"id":9223372036854775807,"note":"\\"9223372036854775807\\"","n":1.2e-4}'));
  const parse = JSON.parse;
  t.mock.method(JSON, "parse", (input, reviver) => parse(input, reviver && ((k, v) => reviver(k, v))));
  const result = await requestJson({ url, method: "GET" });
  assert.deepEqual(result.response, { id: "9223372036854775807", note: '"9223372036854775807"', n: 0.00012 });
});

test("命令行在发送前指出错误参数，错误信息不含输入原文", async t => {
  let calls = 0;
  const url = await serve(t, (_, res) => { calls++; res.end("{}"); });
  for (const [field, value, code] of [
    ["REQUEST_URL", "bad url " + secret, "INVALID_URL"],
    ["REQUEST_METHOD", "", "MISSING_REQUEST_METHOD"],
    ["REQUEST_BODY", secret, "INVALID_JSON_ENV"],
    ["REQUEST_HEADERS", secret, "INVALID_JSON_ENV"],
    ["REQUEST_HEADERS", "[]", "INVALID_JSON_ENV"],
    ["REQUEST_HEADERS", JSON.stringify({ "X-Key": secret + "\x01" }), "INVALID_HEADERS"],
    ["REQUEST_COOKIE", secret + "\x01", "INVALID_COOKIE"],
    ["REQUEST_TIMEOUT_MS", "0", "INVALID_TIMEOUT"],
    ["RESPONSE_FIELDS", secret, "INVALID_JSON_ENV"],
    ...['"code"', "null", "[]", "[null]", '["a..b"]', '["a.  .b"]', "[9223372036854775807]"]
      .map(value => ["RESPONSE_FIELDS", value, "INVALID_FIELDS"]),
  ]) {
    const error = await cli({ REQUEST_URL: url, REQUEST_METHOD: "POST", [field]: value });
    assert.equal(error.requestState, "not-started");
    assert.equal(error.envVar, field);
    assert.equal(error.code, code);
    assert.ok(!JSON.stringify(error).includes(secret));
  }
  assert.equal(calls, 0);
});

test("模块拒绝非法目标、方法、请求体、请求头和超时值", async () => {
  const url = "http://127.0.0.1:1";
  for (const [options, code] of [
    [{ url: "file:///tmp/example" }, "INVALID_URL"], [{ url: "http://user:pw@localhost" }, "INVALID_URL"],
    [{ method: undefined }, "MISSING_REQUEST_METHOD"],
    ...["G ET", "connect", "TRACE", "TRACK"].map(method => [{ method }, "INVALID_METHOD"]),
    [{ method: "get", body: "{}" }, "BODY_NOT_ALLOWED"], [{ method: "HEAD", body: "{}" }, "BODY_NOT_ALLOWED"],
    [{ timeoutMs: 0 }, "INVALID_TIMEOUT"], [{ timeoutMs: 2147483648 }, "INVALID_TIMEOUT"],
    ...[{ "bad name": "x" }, { "X-ID": 2 ** 63 }, { Cookie: "\x01" }, { Expect: "100-continue" }, { Upgrade: "h2c" }]
      .map(headers => [{ headers }, "INVALID_HEADERS"]),
  ]) {
    await assert.rejects(requestJson({ url, method: "POST", ...options }), { code, requestState: "not-started" });
  }
});

test("只接收首次响应，保留 Host，按请求体重算长度，不重发 421 或跟随 307", async t => {
  const calls = [];
  const url = await serve(t, async (req, res) => {
    calls.push([req.method, req.url, req.headers.host, req.headers["content-length"], await text(req)]);
    res.writeHead(calls.length === 1 ? Number(req.url.slice(1)) : 200, { Location: "/next" });
    res.end('{"code":"CHECK"}');
  });
  const headers = { Host: "demo.test", "Content-Length": "12", "Transfer-Encoding": "chunked" };
  for (const [method, body, status = 421] of [
    ["GET"], ["HEAD"], ["POST"], ["POST", '{"msg":"示例"}'], ["DELETE"], ["POST", "{}", 307],
  ]) {
    calls.length = 0;
    const result = await requestJson({ url: url + "/" + status, method, body, headers });
    assert.equal(result.httpStatus, status);
    if (method !== "HEAD") assert.equal(result.response.code, "CHECK");
    const length = ["GET", "HEAD"].includes(method) ? undefined : String(Buffer.byteLength(body ?? ""));
    assert.deepEqual(calls, [[method, "/" + status, "demo.test", length, body ?? ""]]);
  }
});

test("处理压缩响应，HEAD 不解压空正文", async t => {
  const codecs = { gzip: gzipSync, deflate: deflateSync, br: brotliCompressSync };
  const url = await serve(t, (req, res) => {
    const encoding = req.headers["accept-encoding"];
    res.writeHead(200, { "Content-Encoding": encoding });
    res.end(codecs[encoding]('{"message":"成功"}'));
  });
  for (const encoding of Object.keys(codecs)) {
    for (const method of ["GET", "POST", "HEAD"]) {
      const result = await requestJson({ url, method, headers: { "Accept-Encoding": encoding } });
      assert.deepEqual(result.response, method === "HEAD" ? { type: "non-json", length: 0 } : { message: "成功" });
    }
  }
});

test("连接中断与读取超时区分请求状态，不泄露 URL 参数", async t => {
  const url = await serve(t, (req, res) => {
    if (req.method === "POST") return req.socket.destroy();
    res.writeHead(202);
    res.flushHeaders();
  });
  const failed = await cli({ REQUEST_URL: url + "/?key=" + secret, REQUEST_METHOD: "POST" });
  assert.equal(failed.requestState, "attempted");
  assert.equal(failed.targetHost, new URL(url).host);
  assert.equal(typeof failed.cause, "string");
  assert.ok(!JSON.stringify(failed).includes(secret));
  const timeout = await cli({ REQUEST_URL: url, REQUEST_METHOD: "GET", REQUEST_TIMEOUT_MS: "500" });
  assert.equal(timeout.code, "REQUEST_TIMEOUT");
  assert.equal(timeout.requestState, "response-received");
  assert.equal(timeout.httpStatus, 202);
});

test("默认不输出正文或自定义状态，403 仍可提取业务字段，非 JSON 只报告长度", async t => {
  const url = await serve(t, (req, res) => {
    res.writeHead(403, "Issued " + secret);
    res.end(req.url === "/" ? JSON.stringify({ code: "DENIED", token: secret }) : secret);
  });
  const env = { REQUEST_URL: url, REQUEST_METHOD: "GET" };
  const expected = { httpStatus: 403, httpStatusText: "Forbidden", response: { type: "json" } };
  assert.deepEqual(await cli(env), expected);
  assert.deepEqual(await cli({ ...env, RESPONSE_FIELDS: "" }), expected);
  const selected = await cli({ ...env, RESPONSE_FIELDS: '["code","token"]' });
  assert.deepEqual(selected.response, { code: "DENIED", token: "<redacted>" });
  const raw = await cli({ ...env, REQUEST_URL: url + "/raw", RESPONSE_FIELDS: '["code"]' });
  assert.deepEqual(raw.response, { type: "non-json", length: secret.length });
  for (const response of [secret, [secret], 123, null]) {
    assert.deepEqual(summarizeResult({ httpStatus: 200, response }).response, { type: "json" });
  }
});

test("模块只接受非空路径数组，非法路径不回显输入或误报请求未发送", () => {
  const result = { httpStatus: 200, response: { code: 0 } };
  for (const fields of ["code", null, {}, [], [null], [42], [""], ["   "], ["a..b"], [".a"], ["a."],
    ["code", secret + ".   .id"], Array(1)]) {
    assert.throws(() => summarizeResult(result, fields), error => {
      assert.equal(error.code, "INVALID_FIELDS");
      assert.notEqual(error.requestState, "not-started");
      assert.ok(!String(error).includes(secret));
      return true;
    });
  }
  assert.throws(() => summarizeResult({ httpStatus: 204, nonJson: true }, "code"), { code: "INVALID_FIELDS" });
  assert.deepEqual(summarizeResult(result).response, { type: "json" });
  assert.equal(summarizeResult(result, ["code"]).response.code, 0);
});

test("只读选中路径，保留零值、空值和 token 用量，忽略原型属性", () => {
  const response = {
    code: 0, ok: false, data: [{ id: null }], usage: { input_tokens: 17, output_tokens: 0 },
    get unrelated() { throw new Error("不应扫描未选择的字段"); },
  };
  const result = summarizeResult({ httpStatus: 200, response }, [
    "code", "ok", "data", "data.0", "data.0.id", "usage.input_tokens", "usage.output_tokens", "data.constructor", "missing",
  ]);
  assert.deepEqual({ ...result.response }, {
    code: 0, ok: false, data: "<omitted>", "data.0": "<omitted>", "data.0.id": null,
    "usage.input_tokens": 17, "usage.output_tokens": 0,
  });
  assert.deepEqual(result.missingFields, ["data.constructor", "missing"]);
});

test("超限跳过长值和长路径，仍保留后续业务字段，摘要标记与同名业务字段分开", () => {
  const huge = "x".repeat(12000);
  const response = { text: huge, code: 0, success: false, traceId: "trace-93", truncated: false, extra: secret };
  const result = summarizeResult({ httpStatus: 200, response }, [huge, "text", "code", "success", "traceId", "truncated"]);
  assert.ok(JSON.stringify(result).length <= 8192);
  assert.equal(result.truncated, true);
  assert.deepEqual({ ...result.response }, { code: 0, success: false, traceId: "trace-93", truncated: false });
});

test("敏感字段、父路径和文本中的认证参数均不回显", () => {
  const keys = ["csrfToken", "login_token", "X-Session-Id", "Set-Cookie", "authorization", "password", "secret", "api_key"];
  const hints = ["Bearer%20", "Basic ", "API Key: ", "sid=", "/?key=", "/?sig=", "/?api%5Fkey=", "/?access_token="];
  const response = { token: { access: secret }, link: "/items?offset=3" };
  for (const key of keys) response[key] = secret;
  response.messages = hints.map(prefix => prefix + secret);
  const fields = [...keys, "token.access", ...hints.map((_, i) => "messages." + i)];
  const result = summarizeResult({ httpStatus: 200, response }, [...fields, "link", "/?token=" + secret]);
  for (const field of fields) assert.equal(result.response[field], "<redacted>", field);
  assert.equal(result.response.link, "/items?offset=3");
  assert.deepEqual(result.missingFields, ["<redacted>"]);
});

test("串联可在内存使用原始令牌，摘要遮蔽请求头、Cookie、查询和请求体中的凭据回显", async t => {
  const url = await serve(t, (req, res) => {
    if (req.url === "/") return res.end(JSON.stringify({ id: 123, token: secret }));
    assert.equal(req.url, "/123?key=query-dummy&hasToken=1");
    assert.equal(req.headers.authorization, "Bearer " + secret);
    res.end(JSON.stringify({
      code: 0, status: 1, message: "sent successfully", traceId: "trace-190", "query-dummy": true,
      echoes: ["Rejected " + secret, "value: xy", "cookie-dummy", "/log/p%40ss-dummy", 123456789, 234567, 2345678],
    }));
  });
  const first = await requestJson({ url, method: "GET" });
  assert.equal(summarizeResult(first, ["token"]).response.token, "<redacted>");
  const next = await requestJson({
    url: url + "/" + first.response.id + "?key=query-dummy&hasToken=1", method: "POST",
    headers: { Authorization: "Bearer " + first.response.token, "X-API-Key": "123456789" },
    cookie: "lang=en; flag=1; theme=a; sid=xy; session=cookie%2Ddummy",
    body: '{"account":{"password":"p@ss-dummy"},"hasPassword":0,"pin":{"password":234567}}',
  });
  const echoes = next.response.echoes.map((_, i) => "echoes." + i);
  const result = summarizeResult(next, ["code", "status", "message", "traceId", "query-dummy", ...echoes]);
  assert.deepEqual(result.missingFields, ["<redacted>"]);
  for (const field of echoes.slice(0, -1)) assert.equal(result.response[field], "<redacted>", field);
  assert.equal(result.response["echoes.6"], 2345678);
  assert.equal(result.response.code, 0);
  assert.equal(result.response.status, 1);
  assert.equal(result.response.message, "sent successfully");
  assert.equal(result.response.traceId, "trace-190");
});
