/**
 * Contract between this client and the API. openapi.json is generated from the FastAPI app (`make openapi`)
 * and the backend test suite fails if it drifts, so a change on either side breaks one of the two suites.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { z } from 'zod';

import { adminEndpoints } from './admin.ts';
import { accountSchema, endpoints, healthSchema } from './index.ts';

interface JsonSchema {
  type?: string | string[];
  const?: unknown;
  enum?: unknown[];
  default?: unknown;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  anyOf?: JsonSchema[];
  items?: JsonSchema;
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

function resolve(schema: JsonSchema): JsonSchema {
  const name = schema.$ref?.split('/').pop();
  return name ? (openapi.components.schemas[name] ?? assert.fail(`missing component ${name}`)) : schema;
}

function responseSchema(path: string, method: string, status: number): JsonSchema {
  const schema =
    openapi.paths[path]?.[method]?.responses[String(status)]?.content?.['application/json']?.schema;
  assert.ok(schema, `${method.toUpperCase()} ${path} has no ${status} JSON response in the API`);
  return resolve(schema);
}

/** JSON types a schema allows ("null" included), following anyOf and $ref. */
function typesOf(schema: JsonSchema): Set<string> {
  const resolved = resolve(schema);
  if (resolved.anyOf) return new Set(resolved.anyOf.flatMap((option) => [...typesOf(option)]));
  const type = resolved.type ?? (resolved.properties ? 'object' : undefined);
  return new Set(type === undefined ? [] : Array.isArray(type) ? type : [type]);
}

function valuesOf(schema: JsonSchema): unknown[] | undefined {
  const resolved = resolve(schema);
  if (resolved.const !== undefined) return [resolved.const];
  if (resolved.enum) return resolved.enum;
  if (resolved.anyOf) {
    const all = resolved.anyOf.map(valuesOf);
    return all.every((values) => values) ? all.flat() : undefined;
  }
  return undefined;
}

/** The object form of a schema that may also be null (`anyOf: [object, null]`), or the schema itself. */
function objectForm(schema: JsonSchema): JsonSchema {
  const resolved = resolve(schema);
  const option = resolved.anyOf?.map(resolve).find((candidate) => candidate.properties ?? candidate.items);
  return option ?? resolved;
}

/** Every field the client requires is always sent by the API, with types and values the client accepts.
 * Follows nested objects, nullable objects and array items. */
function assertCompatible(client: JsonSchema, server: JsonSchema, label: string): void {
  const ourForm = objectForm(client);
  const theirsResolved = objectForm(server);
  if (ourForm.items) {
    assert.ok(theirsResolved.items, `${label}: the API does not return a list`);
    assertCompatible(ourForm.items, theirsResolved.items, `${label}[]`);
    return;
  }
  client = ourForm;
  for (const field of client.required ?? []) {
    const ours = client.properties?.[field] ?? {};
    const theirs = theirsResolved.properties?.[field];
    assert.ok(theirs, `${label}.${field}: the API does not return this field`);
    assert.ok(
      theirsResolved.required?.includes(field) || 'default' in resolve(theirs),
      `${label}.${field}: the API may omit this field`,
    );
    const ourTypes = typesOf(ours);
    for (const type of typesOf(theirs)) {
      const accepted = ourTypes.has(type) || (type === 'integer' && ourTypes.has('number'));
      assert.ok(accepted, `${label}.${field}: type differs (API may send ${type})`);
    }
    const ourValues = valuesOf(ours);
    if (ourValues) {
      const theirValues = valuesOf(theirs);
      assert.ok(theirValues, `${label}.${field}: the API may send other values`);
      for (const value of theirValues) {
        assert.ok(
          ourValues.includes(value) || value === null,
          `${label}.${field}: the API may send ${String(value)}`,
        );
      }
    }
    const nested = objectForm(ours);
    if (nested.properties ?? nested.items) assertCompatible(ours, theirs, `${label}.${field}`);
  }
}

const everyEndpoint = {
  ...endpoints,
  ...Object.fromEntries(Object.entries(adminEndpoints).map(([k, v]) => [`admin.${k}`, v])),
};

test('every endpoint the client calls exists in the API with the expected success status', () => {
  for (const { method, path, status } of Object.values(everyEndpoint)) {
    const operation = openapi.paths[path]?.[method];
    assert.ok(operation, `${method.toUpperCase()} ${path} is not in openapi.json`);
    assert.ok(
      operation.responses[String(status)],
      `${method.toUpperCase()} ${path} does not answer ${status}`,
    );
  }
});

test('every response schema the client parses matches the API schema', () => {
  for (const [name, { method, path, status, response }] of Object.entries(everyEndpoint)) {
    if (response === null) continue;
    const client = z.toJSONSchema(response as z.ZodType, { io: 'output' }) as JsonSchema;
    assertCompatible(client, responseSchema(path, method, status), name);
  }
});

test('the compatibility check itself catches drift', () => {
  const client = z.toJSONSchema(healthSchema) as JsonSchema;
  const server = responseSchema(endpoints.health.path, endpoints.health.method, 200);
  const withoutVersion = { ...server, properties: { ...server.properties } };
  delete withoutVersion.properties.version;
  assert.throws(() => assertCompatible(client, withoutVersion, 'Health'), /version/);
  const wrongType = {
    ...server,
    properties: { ...server.properties, service: { type: 'integer', default: 1 } },
  };
  assert.throws(() => assertCompatible(client, wrongType, 'Health'), /type differs/);
  const account = z.toJSONSchema(accountSchema) as JsonSchema;
  const accountServer = responseSchema(endpoints.me.path, endpoints.me.method, 200);
  const extraStatus = {
    ...accountServer,
    properties: { ...accountServer.properties, status: { type: 'string', enum: ['active', 'banished'] } },
  };
  assert.throws(() => assertCompatible(account, extraStatus, 'Account'), /banished/);
});

test('the check follows lists and nullable objects', () => {
  const client = z.toJSONSchema(endpoints.waitlists.response, { io: 'output' }) as JsonSchema;
  const server = responseSchema(endpoints.waitlists.path, endpoints.waitlists.method, 200);
  const language = resolve({ $ref: '#/components/schemas/LanguageOut' });
  const withoutCode = { ...language, properties: { ...language.properties } };
  delete withoutCode.properties.code;
  const entry = resolve(server.items ?? {});
  const brokenOffered = {
    type: 'array',
    items: {
      ...entry,
      properties: { ...entry.properties, offered_language: { anyOf: [withoutCode, { type: 'null' }] } },
    },
  };
  assert.throws(() => assertCompatible(client, brokenOffered, 'Waitlists'), /offered_language\.code/);
  assert.throws(() => assertCompatible(client, { type: 'object' }, 'Waitlists'), /not return a list/);
});

test('every admin route in the API has a client endpoint', () => {
  const ours = new Set(Object.values(adminEndpoints).map(({ method, path }) => `${method} ${path}`));
  for (const [path, operations] of Object.entries(openapi.paths)) {
    if (!path.startsWith('/admin/')) continue;
    for (const method of Object.keys(operations)) {
      assert.ok(
        ours.has(`${method} ${path}`),
        `${method.toUpperCase()} ${path} has no admin client endpoint`,
      );
    }
  }
});
