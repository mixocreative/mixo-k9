// Checks a value against one of the JSON schemas in schemas/ (JSON Schema 2020-12, ajv).
// Every schema file is loaded, so a schema added to the folder needs no change here.
// shortcut: ajv compiles schemas with `new Function`, which a strict Content-Security-Policy blocks; switch to
// ajv's standalone (precompiled) validators when the site first sets a CSP.
import Ajv2020 from 'ajv/dist/2020';

const ajv = new Ajv2020({ allErrors: true });
// All schemas are added before any is used, so a $ref from one file to another resolves.
const files = import.meta.glob('../../schemas/*.json', { eager: true, import: 'default' });
for (const schema of Object.values(files)) ajv.addSchema(schema as object);

/**
 * Input: a schema's $id ("catalogue-pose.schema.json") and any value. Output: null if the value fits,
 * else the reasons as one line of text. Throws only if no schema has that $id (a bug, not bad data).
 */
export function validateSchema(schemaId: string, value: unknown): string | null {
  const validate = ajv.getSchema(schemaId);
  if (!validate) throw new Error(`no schema with $id ${schemaId}`);
  return validate(value) ? null : ajv.errorsText(validate.errors);
}
