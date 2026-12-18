/**
 * Contract between this client and the API. openapi.json is generated from the FastAPI app (`make openapi`)
 * and the backend test suite fails if it drifts, so a change on either side breaks one of the two suites.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { z } from 'zod';

import { endpoints, healthSchema } from './index.ts';

interface JsonSchema {
  type?: string;
  const?: unknown;
  enum?: unknown[];
  default?: unknown;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  $ref?: string;
}
interface OpenApi {
  paths: Record<
    string,
    Record<string, { responses: Record<string, { content?: Record<string, { schema: JsonSchema }> }> }>
  >;
  components: { schemas: Record<string, JsonSchema> };
}

const openapi = JSON.parse(readFileSync(new URL('../openapi.json', import.meta.url), 'utf8')) as OpenApi;

function responseSchema(path: string, method: string): JsonSchema {
  const schema = openapi.paths[path]?.[method]?.responses['200']?.content?.['application/json']?.schema;
  assert.ok(schema, `${method.toUpperCase()} ${path} has no 200 JSON response in the API`);
  const name = schema.$ref?.split('/').pop();
  return name ? (openapi.components.schemas[name] ?? assert.fail(`missing component ${name}`)) : schema;
}

/** Every field the client requires is always sent by the API, with a compatible type and value. */
function assertCompatible(client: JsonSchema, server: JsonSchema, label: string): void {
  for (const field of client.required ?? []) {
    const ours = client.properties?.[field];
    const theirs = server.properties?.[field];
    assert.ok(theirs, `${label}.${field}: the API does not return this field`);
    assert.ok(
      server.required?.includes(field) || 'default' in theirs,
      `${label}.${field}: the API may omit this field`,
    );
    assert.equal(theirs.type, ours?.type, `${label}.${field}: type differs`);
    if (ours?.const !== undefined) {
      const allowed = theirs.const !== undefined ? [theirs.const] : theirs.enum;
      assert.deepEqual(allowed, [ours.const], `${label}.${field}: the API may send other values`);
    }
  }
}

test('every endpoint the client calls exists in the API', () => {
  for (const { method, path } of Object.values(endpoints)) {
    assert.ok(openapi.paths[path]?.[method], `${method.toUpperCase()} ${path} is not in openapi.json`);
  }
});

test('Health response matches the API schema', () => {
  const client = z.toJSONSchema(healthSchema) as JsonSchema;
  assertCompatible(client, responseSchema(endpoints.health.path, endpoints.health.method), 'Health');
});

test('the compatibility check itself catches drift', () => {
  const client = z.toJSONSchema(healthSchema) as JsonSchema;
  const server = responseSchema(endpoints.health.path, endpoints.health.method);
  const withoutVersion = { ...server, properties: { ...server.properties } };
  delete withoutVersion.properties.version;
  assert.throws(() => assertCompatible(client, withoutVersion, 'Health'), /version/);
  const wrongType = {
    ...server,
    properties: { ...server.properties, service: { type: 'integer', default: 1 } },
  };
  assert.throws(() => assertCompatible(client, wrongType, 'Health'), /type differs/);
});
