// Writes a mesh as a 3MF file: one object, in millimetres, zipped with the two package files 3MF requires.
import type { TriangleMesh } from './triangleMesh';
import { writeStoredZip } from './writeStoredZip';

export const THREE_MF_MODEL_PATH = '3D/3dmodel.model';

const CONTENT_TYPES =
  '<?xml version="1.0" encoding="UTF-8"?>' +
  '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
  '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
  '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>' +
  '</Types>';

const RELATIONSHIPS =
  '<?xml version="1.0" encoding="UTF-8"?>' +
  '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
  `<Relationship Target="/${THREE_MF_MODEL_PATH}" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>` +
  '</Relationships>';

/**
 * Input: a mesh already in millimetres (scaleToPrintMm). Output: the .3mf file's bytes. Pure.
 * Trap: unlike STL, 3MF states its unit and keeps shared vertices, so the mesh must be welded going in;
 * a slicer reads a 3MF of unwelded triangles as an open surface.
 * Trap: coordinates are written with every digit JavaScript gives the float32, so re-reading returns the same
 * float32. Rounding them to "enough" decimals moves vertices and can open a closed mesh.
 * Separate parts are written as one object; a slicer splits them by connection.
 */
export function writeThreeMf(meshMm: TriangleMesh): Uint8Array<ArrayBuffer> {
  const { positions, indices } = meshMm;
  const xml: string[] = [
    '<?xml version="1.0" encoding="UTF-8"?>\n',
    '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n',
    '<resources><object id="1" type="model"><mesh>\n<vertices>\n',
  ];
  for (let i = 0; i < positions.length; i += 3) {
    xml.push(`<vertex x="${positions[i]}" y="${positions[i + 1]}" z="${positions[i + 2]}"/>\n`);
  }
  xml.push('</vertices>\n<triangles>\n');
  for (let i = 0; i < indices.length; i += 3) {
    xml.push(`<triangle v1="${indices[i]}" v2="${indices[i + 1]}" v3="${indices[i + 2]}"/>\n`);
  }
  xml.push('</triangles>\n</mesh></object></resources>\n<build><item objectid="1"/></build>\n</model>\n');

  const encode = (text: string): Uint8Array => new TextEncoder().encode(text);
  // [Content_Types].xml comes first: package readers that stream the zip expect it before the parts.
  return writeStoredZip([
    { path: '[Content_Types].xml', bytes: encode(CONTENT_TYPES) },
    { path: '_rels/.rels', bytes: encode(RELATIONSHIPS) },
    { path: THREE_MF_MODEL_PATH, bytes: encode(xml.join('')) },
  ]);
}
