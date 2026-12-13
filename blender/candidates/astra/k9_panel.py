"""K9 — paste this whole file in Blender's Text Editor and press Run Script.
Open the 3D View sidebar (N), then K9. Create the master, create a named dog,
fit its independent rig, and put closed detail meshes in that dog's collection.
Parent each mesh to its rig and add an Armature modifier targeting that rig.
Check before exporting. Select a dog's mesh/rig or its collection to choose it.
Rerunning this text reloads the panel; nothing is installed or saved to preferences.

Headless: blender -b dogs.blend --python k9_panel.py -- --check Labrador
          blender -b dogs.blend --python k9_panel.py -- --export-all --out DIR
          blender -b --factory-startup --python k9_panel.py -- --selftest
Check is an authoring check, NOT a certification of Printable: intersections,
print part counts, anatomical approval and production package checks remain separate.
"""
import argparse
import bpy
import bmesh
import datetime
import json
import os
from pathlib import Path
import re
import sys
import textwrap
from contextlib import contextmanager

# Metres, Blender +Z up, +Y forward, +X anatomical left. glTF's exporter rotates
# +Z to +Y and forward to -Z; do not rotate/scale the dog a second time.
# Editable starter anatomy, not the frozen rig-1.0.0 schema (O-RIG is still open).
# A root has no parent by definition; all other bones have an explicit parent.
# name, parent, head, tail. Withers at z=.57; paws stand on z=0.
BONES = [
    ('root', None, (0,0,0), (0,0,.12)),
    ('pelvis', 'root', (0,-.25,.48), (0,-.15,.50)),
    ('spine.01', 'pelvis', (0,-.15,.50), (0,0,.53)),
    ('spine.02', 'spine.01', (0,0,.53), (0,.17,.56)),
    ('withers', 'spine.02', (0,.17,.56), (0,.24,.57)),
    ('neck.01', 'withers', (0,.24,.57), (0,.32,.65)),
    ('neck.02', 'neck.01', (0,.32,.65), (0,.38,.70)),
    ('head', 'neck.02', (0,.38,.70), (0,.52,.70)),
    ('muzzle', 'head', (0,.52,.70), (0,.65,.67)),
    ('jaw', 'head', (0,.41,.65), (0,.63,.62)),
    ('tongue.01', 'jaw', (0,.46,.635), (0,.52,.635)),
    ('tongue.02', 'tongue.01', (0,.52,.635), (0,.58,.635)),
    ('tongue.03', 'tongue.02', (0,.58,.635), (0,.64,.635)),
    ('tail.01', 'pelvis', (0,-.25,.48), (0,-.37,.47)),
    ('tail.02', 'tail.01', (0,-.37,.47), (0,-.49,.44)),
    ('tail.03', 'tail.02', (0,-.49,.44), (0,-.61,.40)),
    ('tail.04', 'tail.03', (0,-.61,.40), (0,-.71,.36)),
    ('tail.05', 'tail.04', (0,-.71,.36), (0,-.79,.32)),
    ('shoulder.L', 'withers', (.06,.20,.55), (.12,.22,.43)),
    ('upper_arm.L', 'shoulder.L', (.12,.22,.43), (.12,.12,.29)),
    ('forearm.L', 'upper_arm.L', (.12,.12,.29), (.12,.22,.09)),
    ('wrist.L', 'forearm.L', (.12,.22,.09), (.12,.23,.04)),
    ('front_paw.L', 'wrist.L', (.12,.23,.04), (.12,.32,.025)),
    ('shoulder.R', 'withers', (-.06,.20,.55), (-.12,.22,.43)),
    ('upper_arm.R', 'shoulder.R', (-.12,.22,.43), (-.12,.12,.29)),
    ('forearm.R', 'upper_arm.R', (-.12,.12,.29), (-.12,.22,.09)),
    ('wrist.R', 'forearm.R', (-.12,.22,.09), (-.12,.23,.04)),
    ('front_paw.R', 'wrist.R', (-.12,.23,.04), (-.12,.32,.025)),
    ('thigh.L', 'pelvis', (.11,-.24,.47), (.13,-.12,.28)),
    ('shin.L', 'thigh.L', (.13,-.12,.28), (.13,-.29,.12)),
    ('hock.L', 'shin.L', (.13,-.29,.12), (.13,-.26,.04)),
    ('hind_paw.L', 'hock.L', (.13,-.26,.04), (.13,-.16,.025)),
    ('thigh.R', 'pelvis', (-.11,-.24,.47), (-.13,-.12,.28)),
    ('shin.R', 'thigh.R', (-.13,-.12,.28), (-.13,-.29,.12)),
    ('hock.R', 'shin.R', (-.13,-.29,.12), (-.13,-.26,.04)),
    ('hind_paw.R', 'hock.R', (-.13,-.26,.04), (-.13,-.16,.025)),
    ('ear.01.L', 'head', (.075,.39,.73), (.14,.38,.68)),
    ('ear.02.L', 'ear.01.L', (.14,.38,.68), (.15,.41,.60)),
    ('ear.03.L', 'ear.02.L', (.15,.41,.60), (.14,.43,.55)),
    ('ear.01.R', 'head', (-.075,.39,.73), (-.14,.38,.68)),
    ('ear.02.R', 'ear.01.R', (-.14,.38,.68), (-.15,.41,.60)),
    ('ear.03.R', 'ear.02.R', (-.15,.41,.60), (-.14,.43,.55)),
    ('eye.L', 'head', (.065,.48,.715), (.065,.515,.715)),
    ('eye.R', 'head', (-.065,.48,.715), (-.065,.515,.715)),
    ('eyelid_upper.L', 'head', (.065,.48,.735), (.065,.51,.735)),
    ('eyelid_lower.L', 'head', (.065,.48,.695), (.065,.51,.695)),
    ('eyelid_upper.R', 'head', (-.065,.48,.735), (-.065,.51,.735)),
    ('eyelid_lower.R', 'head', (-.065,.48,.695), (-.065,.51,.695)),
]
MASTER = 'K9_RIG_MASTER'
REGISTRY = '_k9_astra_classes'
REPORTS = {}


def object_mode():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


@contextmanager
def focused(obj):
    """Restore selection and visibility even if editing/export raises an error."""
    object_mode()
    layer = bpy.context.view_layer
    active = layer.objects.active
    selected = list(bpy.context.selected_objects)
    hidden = (obj.hide_get(), obj.hide_viewport, obj.hide_select)
    try:
        bpy.ops.object.select_all(action='DESELECT')
        obj.hide_viewport = False
        obj.hide_select = False
        obj.hide_set(False)
        obj.select_set(True)
        layer.objects.active = obj
        yield
    finally:
        object_mode()
        bpy.ops.object.select_all(action='DESELECT')
        obj.hide_set(hidden[0])
        obj.hide_viewport, obj.hide_select = hidden[1:]
        for item in selected:
            if item.name in layer.objects:
                item.select_set(True)
        if active and active.name in layer.objects:
            layer.objects.active = active


def master():
    obj = bpy.data.objects.get(MASTER)
    if not obj or obj.type != 'ARMATURE':
        raise ValueError('Create the master rig first; K9_RIG_MASTER must be an armature.')
    return obj


def create_master():
    if MASTER in bpy.data.objects or 'K9_MASTER' in bpy.data.collections:
        raise ValueError('Master already exists. Keep it, or rename the existing master and collection first.')
    collection = bpy.data.collections.new('K9_MASTER')
    bpy.context.scene.collection.children.link(collection)
    rig = bpy.data.objects.new(MASTER, bpy.data.armatures.new(MASTER))
    collection.objects.link(rig)
    with focused(rig):
        bpy.ops.object.mode_set(mode='EDIT')
        for name, parent, head, tail in BONES:
            bone = rig.data.edit_bones.new(name)
            bone.head, bone.tail = head, tail
            bone.parent = rig.data.edit_bones.get(parent) if parent else None
        bpy.ops.object.mode_set(mode='OBJECT')
    rig.hide_render = True
    rig.hide_set(True)
    units = bpy.context.scene.unit_settings
    units.system, units.scale_length, units.length_unit = 'METRIC', 1.0, 'MILLIMETERS'
    return rig


def valid_name(name):
    # A breed is also a directory component on Windows. Never permit path escape.
    if (not name or name != name.strip() or len(name.encode('utf8')) > 48
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name.endswith('.')
            or name in {'.', '..', 'K9_MASTER'}
            or name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',
                *('COM'+str(i) for i in range(1,10)), *('LPT'+str(i) for i in range(1,10))}):
        raise ValueError('Use a breed name of 1–48 UTF-8 bytes, without path characters or reserved Windows names.')


def new_dog(name):
    valid_name(name)
    source = master()
    if name in bpy.data.collections or name+'_rig' in bpy.data.objects:
        raise ValueError('That breed collection or rig name already exists. Choose another name.')
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    collection['k9_dog'] = True
    rig = source.copy()
    rig.data = source.data.copy()  # Essential: fitting one breed must never refit another.
    rig.name = name+'_rig'
    collection.objects.link(rig)
    rig.hide_viewport = rig.hide_render = rig.hide_select = False
    rig.hide_set(False)
    rig.show_in_front = True
    object_mode()
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    return collection


def dogs():
    return sorted((c for c in bpy.context.scene.collection.children_recursive
                   if c.get('k9_dog')), key=lambda c: c.name.casefold())


def active_dog():
    obj = bpy.context.view_layer.objects.active
    matches = [c for c in dogs() if obj and obj.name in c.all_objects]
    if len(matches) == 1:
        return matches[0]
    current = bpy.context.view_layer.active_layer_collection.collection
    if current in dogs():
        return current
    raise ValueError('Select a mesh or rig in one dog collection, or select its collection in the Outliner.')


def dog_rig(collection):
    rigs = [o for o in collection.all_objects if o.type == 'ARMATURE']
    return rigs[0] if len(rigs) == 1 else None


def check(collection):
    object_mode()  # Flush Edit Mode changes before inspecting mesh/armature data.
    issues = []
    def issue(code, sentence, fix, obj=None, severity='error'):
        issues.append(dict(code=code, message=sentence, fix=fix,
                           object=obj.name if obj else None, severity=severity))
    try:
        source = master()
    except ValueError as exc:
        source = None
        issue('MASTER_MISSING', str(exc), 'Create or restore K9_RIG_MASTER.')
    rig = dog_rig(collection)
    if not rig:
        issue('RIG_MISSING', 'The dog must have exactly one armature.',
              'Restore its independent rig copy; move unrelated armatures out.')
    elif source:
        if rig == source or rig.data == source.data or rig.data.users > 1:
            issue('RIG_SHARED', 'This rig shares its bone data.', 'Make the armature data single-user.', rig)
        expected, actual = source.data.bones, rig.data.bones
        for name in sorted(set(expected.keys()) - set(actual.keys())):
            issue('BONE_MISSING', f'Bone {name} is missing (or renamed).', 'Restore its name or use Sync from master.', rig)
        for name in sorted(set(actual.keys()) - set(expected.keys())):
            issue('BONE_EXTRA', f'Bone {name} is extra (or renamed).', 'Restore its semantic name or remove it after reviewing weights.', rig)
        for bone in actual:
            if bone.name in expected:
                parent = lambda b: b.parent.name if b.parent else None
                if parent(bone) != parent(expected[bone.name]):
                    issue('BONE_PARENT', f'{bone.name} has the wrong parent.',
                          f'Set its parent to {parent(expected[bone.name]) or "none"} in Edit Mode.', rig)
    units = bpy.context.scene.unit_settings
    if units.system != 'METRIC' or abs(units.scale_length - 1) > 1e-6:
        issue('UNITS', 'Scene units must be Metric with Unit Scale 1.0.',
              'Set Scene > Units to Metric, Unit Scale 1.0; keep geometry in metres.', rig)
    if units.length_unit != 'MILLIMETERS':
        issue('UNIT_DISPLAY', 'Length display is not millimetres.', 'Set Scene > Units > Length to Millimeters.', severity='warning')
    meshes = [o for o in collection.all_objects if o.type == 'MESH']
    if not meshes:
        issue('MESH_MISSING', 'This dog has no mesh.', 'Put its closed detail mesh in this collection.', rig)
    for obj in ([rig] if rig else []) + meshes:
        if any(abs(s - 1) > 1e-6 for s in obj.scale):
            issue('SCALE', f'{obj.name} has unapplied object scale.', 'In Object Mode use Object > Apply > Scale, then recheck weights.', obj)
    for obj in meshes:
        if not rig or obj.parent != rig:
            issue('MESH_PARENT', f'{obj.name} is not parented to its rig.', 'Parent the mesh to this dog rig with Keep Transform.', obj)
        mods = [m for m in obj.modifiers if m.type == 'ARMATURE']
        if not rig or len(mods) != 1 or mods[0].object != rig or not mods[0].show_viewport:
            issue('ARMATURE_MODIFIER', f'{obj.name} needs one enabled Armature modifier targeting its rig.', 'Add or correct its Armature modifier.', obj)
        bm = bmesh.new()
        try:
            bm.from_mesh(obj.data)
            boundary = sum(e.is_boundary for e in bm.edges)
            other = sum(not e.is_manifold and not e.is_boundary for e in bm.edges)
            loose = sum(not v.link_edges for v in bm.verts)
            if not bm.faces or boundary or other or loose:
                issue('MESH_MANIFOLD', f'{obj.name}: {boundary} boundary edges, {other} other non-manifold edges, {loose} loose vertices; {len(bm.faces)} faces.',
                      'Close holes, remove loose geometry and repair edges until every edge has two faces.', obj)
        finally:
            bm.free()
        if rig:
            groups = {g.index for g in obj.vertex_groups if g.name in rig.data.bones and rig.data.bones[g.name].use_deform}
            unweighted = sum(not any(g.group in groups and g.weight > 0 for g in v.groups) for v in obj.data.vertices)
            if unweighted:
                issue('WEIGHTS', f'{obj.name} has {unweighted} vertices without deform-bone weights.', 'Weight every vertex to this rig before export.', obj)
    report = dict(breed=collection.name, ok=not any(i['severity']=='error' for i in issues), issues=issues)
    REPORTS[collection.name] = report
    return report


def sync(collection):
    source, rig = master(), dog_rig(collection)
    if not rig or rig.data == source.data or rig.data.users > 1:
        raise ValueError('Sync needs exactly one independent dog rig.')
    added = []
    with focused(rig):
        bpy.ops.object.mode_set(mode='EDIT')
        pending = [b for b in source.data.bones if b.name not in rig.data.edit_bones]
        while pending:
            ready = [b for b in pending if not b.parent or b.parent.name in rig.data.edit_bones]
            if not ready:
                raise ValueError('Master hierarchy could not be resolved.')
            for bone in ready:
                target = rig.data.edit_bones.new(bone.name)
                transform = bone.matrix_local.copy()
                if bone.parent:
                    parent = rig.data.edit_bones[bone.parent.name]
                    # Parent-rest frame preserves a breed's fitted parent rotation/position.
                    transform = parent.matrix @ bone.parent.matrix_local.inverted() @ transform
                    target.parent = parent
                target.matrix = transform
                target.length = bone.length
                target.use_deform = bone.use_deform
                added.append(bone.name)
                pending.remove(bone)
        bpy.ops.object.mode_set(mode='OBJECT')
    return added


def backup():
    if not bpy.data.filepath:
        return None
    path = Path(bpy.data.filepath)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    dest = path.with_name(path.stem+'.backup-'+stamp+'.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), copy=True)
    return str(dest)


def export_dog(collection, out):
    report = check(collection)
    if not report['ok']:
        return report
    valid_name(collection.name)
    if not out.strip():
        raise ValueError('Choose an output folder.')
    if out.startswith('//') and not bpy.data.filepath:
        raise ValueError('Save the blend first or choose an absolute output folder.')
    dest = Path(bpy.path.abspath(out)).resolve() / collection.name / 'detail.glb'
    dest.parent.mkdir(parents=True, exist_ok=True)
    rig = dog_rig(collection)
    objects = [o for o in collection.all_objects if o.type in {'MESH', 'ARMATURE'}]
    # A temporary scene isolates this dog, including objects hidden in the source
    # view layer. Linked objects keep mesh, shape keys, weights and rig unchanged.
    original_scene = bpy.context.window.scene
    temporary = bpy.data.scenes.new('K9 export temporary')
    visibility = [(o, o.hide_viewport, o.hide_select) for o in objects]
    try:
        for obj in objects:
            temporary.collection.objects.link(obj)
            obj.hide_viewport = obj.hide_select = False
        bpy.context.window.scene = temporary
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = rig
        result = bpy.ops.export_scene.gltf(filepath=str(dest), export_format='GLB',
            use_selection=True, use_active_scene=True, export_yup=True, export_apply=False,
            export_skins=True, export_morph=True, export_animations=False,
            export_def_bones=False)
        if 'FINISHED' not in result:
            raise RuntimeError('glTF exporter cancelled.')
    finally:
        bpy.context.window.scene = original_scene
        for obj, viewport, selectable in visibility:
            obj.hide_viewport, obj.hide_select = viewport, selectable
        bpy.data.scenes.remove(temporary)
    report['path'] = str(dest)
    return report


def export_all(out):
    collections = dogs()
    if not collections:
        raise ValueError('No dog collections exist. Use New dog from master first.')
    saved_backup = backup()  # Save current in-memory work, not just the last disk version.
    reports = [export_dog(c, out) for c in collections]
    return dict(ok=all(r['ok'] for r in reports), backup=saved_backup, dogs=reports)


def select_faults(report):
    object_mode()
    objects = [bpy.data.objects.get(i['object']) for i in report['issues'] if i['object']]
    objects = [o for o in objects if o and o.name in bpy.context.view_layer.objects]
    if objects:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in objects:
            obj.hide_set(False)
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]


class K9_OT_action(bpy.types.Operator):
    bl_idname = 'k9_astra.action'
    bl_label = 'K9 action'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.StringProperty()
    breed: bpy.props.StringProperty(name='Breed name', default='Labrador')

    def invoke(self, context, event):
        if self.action == 'NEW':
            return context.window_manager.invoke_props_dialog(self)
        return self.execute(context)

    def draw(self, context):
        self.layout.prop(self, 'breed')

    def execute(self, context):
        try:
            if self.action == 'MASTER':
                create_master()
                self.report({'INFO'}, 'Created the hidden master; units set to metres with millimetre display.')
            elif self.action == 'NEW':
                new_dog(self.breed)
                self.report({'INFO'}, 'Created independent rig for '+self.breed)
            elif self.action == 'ALL':
                result = export_all(context.scene.k9_astra_out)
                self.report({'INFO'} if result['ok'] else {'ERROR'}, 'Export all finished.' if result['ok'] else 'Some dogs failed Check. Select each dog to see its report.')
                if not result['ok']:
                    return {'CANCELLED'}
            else:
                collection = active_dog()
                if self.action == 'SYNC':
                    added = sync(collection)
                    check(collection)
                    self.report({'INFO'}, 'Added: '+(', '.join(added) or 'none; existing bones kept.'))
                else:
                    report = export_dog(collection, context.scene.k9_astra_out) if self.action == 'EXPORT' else check(collection)
                    select_faults(report)
                    self.report({'INFO'} if report['ok'] else {'ERROR'}, 'Check passed.' if report['ok'] else f"{len(report['issues'])} issues; see the K9 panel.")
                    if not report['ok']:
                        return {'CANCELLED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class K9_PT_panel(bpy.types.Panel):
    bl_label = 'K9 dogs'
    bl_idname = 'K9_ASTRA_PT_panel'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'K9'

    def draw(self, context):
        layout = self.layout
        for action, label in [('MASTER','Create master rig'), ('NEW','New dog from master')]:
            layout.operator(K9_OT_action.bl_idname, text=label).action = action
        layout.separator()
        try:
            collection = active_dog()
            layout.label(text='Dog: '+collection.name)
        except ValueError:
            collection = None
            layout.label(text='Select a dog mesh, rig or collection.', icon='INFO')
        col = layout.column()
        col.enabled = collection is not None
        for action, label in [('CHECK','Check'), ('SYNC','Sync from master')]:
            col.operator(K9_OT_action.bl_idname, text=label).action = action
        layout.prop(context.scene, 'k9_astra_out', text='Output')
        row = layout.row()
        row.enabled = collection is not None
        row.operator(K9_OT_action.bl_idname, text='Export selected').action = 'EXPORT'
        layout.operator(K9_OT_action.bl_idname, text='Export all').action = 'ALL'
        if collection and collection.name in REPORTS:
            report = REPORTS[collection.name]
            layout.label(text='Last check — run again after edits')
            if not report['issues']:
                layout.label(text='Check passed', icon='CHECKMARK')
            width = max(20, int(context.region.width / 7) - 5)
            for issue in report['issues']:
                box = layout.box()
                box.label(text=issue['code'], icon='ERROR' if issue['severity']=='error' else 'INFO')
                for message in (issue['message'], 'Fix: '+issue['fix']):
                    for line in textwrap.wrap(message, width):
                        box.label(text=line)


CLASSES = (K9_OT_action, K9_PT_panel)


def register():
    # Store actual class objects, not names: pasted text creates new Python classes.
    previous = getattr(bpy, REGISTRY, ())
    for cls in reversed(previous):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
    for cls in CLASSES:
        existing = getattr(bpy.types, cls.__name__, None)
        if existing and existing.is_registered:
            bpy.utils.unregister_class(existing)
        bpy.utils.register_class(cls)
    setattr(bpy, REGISTRY, CLASSES)
    if not hasattr(bpy.types.Scene, 'k9_astra_out'):
        bpy.types.Scene.k9_astra_out = bpy.props.StringProperty(name='Output folder', subtype='DIR_PATH', default='//k9_out')


def selftest(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    create_master()
    collection = new_dog('Selftest')
    rig = dog_rig(collection)
    bpy.ops.mesh.primitive_cube_add(size=.2, location=(0,0,.4))
    obj = bpy.context.object
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.parent = rig
    obj.modifiers.new('Skin', 'ARMATURE').object = rig
    obj.vertex_groups.new(name='spine.01').add(list(range(len(obj.data.vertices))), 1, 'REPLACE')
    obj.shape_key_add(name='Basis')
    key = obj.shape_key_add(name='Fit')
    key.data[0].co.z += .01
    assert rig.data != master().data
    report = export_dog(collection, out)
    assert report['ok'], report
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=report['path'])
    imported = [o for o in bpy.data.objects if o not in before]
    imported_rigs = [o for o in imported if o.type == 'ARMATURE']
    assert len(imported_rigs) == 1, 'Missing imported skin'
    assert set(imported_rigs[0].data.bones.keys()) == {b[0] for b in BONES}, 'Bone names changed'
    imported_mesh = next(o for o in imported if o.type == 'MESH')
    assert imported_mesh.data.shape_keys and 'Fit' in imported_mesh.data.shape_keys.key_blocks, 'Morph lost'
    return dict(ok=True, result='PASS', bones=len(BONES), path=report['path'], checks=['closed skinned mesh', 'independent rig', 'all bone names round-trip', 'morph round-trip'])


def main():
    parser = argparse.ArgumentParser(description='K9 Blender authoring panel')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', metavar='BREED')
    group.add_argument('--export-all', action='store_true')
    group.add_argument('--selftest', action='store_true')
    parser.add_argument('--out', default=None)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    try:
        if args.selftest:
            out = args.out or str(Path(__file__).resolve().parent / 'out')
            result = selftest(out)
        elif args.check:
            collection = next((c for c in dogs() if c.name == args.check), None)
            if not collection:
                raise ValueError('Dog collection not found: '+args.check)
            result = check(collection)
        else:
            result = export_all(args.out or bpy.context.scene.k9_astra_out)
    except Exception as exc:
        result = dict(ok=False, result='FAIL', error=str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)
    if not result['ok']:
        # Blender otherwise exits 0 for Python exceptions unless the caller adds
        # --python-exit-code. A deliberate batch failure must be reliable alone.
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)


register()
if __name__ == '__main__' and '--' in sys.argv and bpy.app.background:
    main()

