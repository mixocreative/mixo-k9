// Writes a mesh as a 3MF file: one object, in millimetres, zipped with the two package files 3MF requires.
// With colours it is a full-colour 3MF: the 3MF Materials and Properties Extension's `colorgroup`, each triangle
// naming the colour of its three corners (`pid`, `p1`, `p2`, `p3`), which a reader blends across the face.
import { linearToSrgb8 } from '../colour/mixCoatColour';
import type { TriangleMesh } from './triangleMesh';
import { writeStoredZip } from './writeStoredZip';

export const THREE_MF_MODEL_PATH = '3D/3dmodel.model';
export const THREE_MF_MATERIALS_NS = 'http://schemas.microsoft.com/3dmanufacturing/material/2015/02';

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
 *
 * `rgb` (r, g, b per vertex, linear light) makes it full colour. The colours are written as sRGB `#RRGGBB`,
 * each distinct colour once, in a `colorgroup` of the Materials extension (namespace `m`), which is what
 * full-colour print software reads (Mimaki 3D Link, Stratasys GrabCAD Print, HP SmartStream, Microsoft 3D
 * Builder, anything built on lib3mf). Trap: filament slicers (PrusaSlicer, Bambu Studio, OrcaSlicer, Cura) keep
 * their multi-colour painting in their own private attributes; they open this file as the shape and ignore the
 * colours. Not a bug of the file: there is no shared format they all read.
 * Trap: a triangle of one colour names it once (`p1` only), as the extension allows; a reader must not be
 * handed p2 and p3 it does not need, the file of a rebuilt dog is large enough.
 */
export function writeThreeMf(meshMm: TriangleMesh, rgb: Float32Array | null = null): Uint8Array<ArrayBuffer> {
  const { positions, indices } = meshMm;
  const xml: string[] = [
    '<?xml version="1.0" encoding="UTF-8"?>\n',
    `<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"${rgb ? ` xmlns:m="${THREE_MF_MATERIALS_NS}"` : ''}>\n`,
    '<resources>',
  ];
  // Each vertex's place in the colour group; distinct colours only (a coat has a few thousand, not one per vertex).
  const colourOf = new Uint32Array(rgb ? positions.length / 3 : 0);
  if (rgb) {
    const places = new Map<number, number>();
    xml.push('<m:colorgroup id="2">\n');
    for (let vertex = 0; vertex < colourOf.length; vertex++) {
      const packed = (linearToSrgb8(rgb[vertex * 3]) << 16) | (linearToSrgb8(rgb[vertex * 3 + 1]) << 8) | linearToSrgb8(rgb[vertex * 3 + 2]);
      let place = places.get(packed);
      if (place === undefined) {
        places.set(packed, (place = places.size));
        xml.push(`<m:color color="#${packed.toString(16).padStart(6, '0').toUpperCase()}"/>\n`);
      }
      colourOf[vertex] = place;
    }
    xml.push('</m:colorgroup>\n');
  }
  xml.push(`<object id="1" type="model"${rgb ? ' pid="2" pindex="0"' : ''}><mesh>\n<vertices>\n`);
  for (let i = 0; i < positions.length; i += 3) {
    xml.push(`<vertex x="${positions[i]}" y="${positions[i + 1]}" z="${positions[i + 2]}"/>\n`);
  }
  xml.push('</vertices>\n<triangles>\n');
  for (let i = 0; i < indices.length; i += 3) {
    const [p1, p2, p3] = [colourOf[indices[i]], colourOf[indices[i + 1]], colourOf[indices[i + 2]]];
    const colours = !rgb ? '' : p1 === p2 && p1 === p3 ? ` pid="2" p1="${p1}"` : ` pid="2" p1="${p1}" p2="${p2}" p3="${p3}"`;
    xml.push(`<triangle v1="${indices[i]}" v2="${indices[i + 1]}" v3="${indices[i + 2]}"${colours}/>\n`);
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
