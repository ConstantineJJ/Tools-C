import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import check
import glb_inspect
import handoff_snapshot as handoff
import mcp_runtime
import mcp_deployment
import export_validate
import python_preflight
import read_blender_skill
import sync_blender


def snapshot():
    return dict(schema_version=1,stage='animation',blender_version='fixture',frame=1,fps=24,
                objects=[dict(name='Mesh',type='MESH',parent=None,parent_bone='',matrix_world=[1.,0,0,0,0,1.,0,0,0,0,1.,0,0,0,0,1.],
                    geometry=dict(vertices=3,edges=3,polygons=1,triangles=1,sha256='a'*64),bones=[],materials=['Mat'])],
                actions=[dict(name='Wave',range=[1,25])],protected_objects=['Mesh'],blockers=[],
                verification=dict(structural='PASS',visual='SKIP',evidence=[],reason='Fixture structure only'))


def glb(doc=None,binary=None):
    if binary is None: binary=struct.pack('<9f',0,0,0,1,0,0,0,1,0)
    if doc is None:
        doc=dict(asset=dict(version='2.0'),buffers=[dict(byteLength=len(binary))],
                 bufferViews=[dict(buffer=0,byteLength=len(binary))],
                 accessors=[dict(bufferView=0,componentType=5126,count=3,type='VEC3')],
                 meshes=[dict(primitives=[dict(attributes=dict(POSITION=0))])],nodes=[dict(mesh=0)],scenes=[dict(nodes=[0])],scene=0)
    raw=json.dumps(doc).encode(); raw+=b' '*((-len(raw))%4)
    data=binary+b'\0'*((-len(binary))%4)
    return struct.pack('<4sII',b'glTF',2,28+len(raw)+len(data))+struct.pack('<II',len(raw),0x4e4f534a)+raw+struct.pack('<II',len(data),0x004e4942)+data


class V4Test(unittest.TestCase):
    def test_snapshot_deterministic_and_protected_geometry_regression(self):
        before=snapshot(); after=copy.deepcopy(before)
        self.assertEqual(handoff.canonical_bytes(before),handoff.canonical_bytes(dict(reversed(list(before.items())))))
        after['objects'][0]['geometry']['sha256']='b'*64
        self.assertEqual(handoff.compare(before,after)['protected_regressions'],['Mesh'])
        after['objects']=[]; after['protected_objects']=[]
        self.assertEqual(handoff.compare(before,after)['protected_regressions'],['Mesh'])

    def test_snapshot_schema_rejects_malformed_and_visual_claims(self):
        for field,value in [('schema_version',True),('frame',float('nan')),('fps',0),('protected_objects',['Missing']),('objects',{}),('actions',[dict(name='Clip',range=[25,1])])]:
            data=snapshot(); data[field]=value
            with self.subTest(field=field),self.assertRaises(check.Violation): handoff.validate(data)
        data=snapshot(); data['verification']['visual']='PASS'
        with self.assertRaises(check.Violation): handoff.validate(data)
        data=snapshot(); data['extra']=1
        with self.assertRaises(check.Violation): handoff.validate(data)

    def test_time_and_actions_are_not_silently_equal(self):
        before=snapshot(); after=copy.deepcopy(before); after['frame']=12; after['actions'][0]['range']=[1,26]
        result=handoff.compare(before,after)
        self.assertFalse(result['comparable_time']); self.assertTrue(result['actions_changed'])

    def test_python_preflight_rejects_before_any_execution(self):
        for code in ['if :\n pass','return 3','break','x="\0"']:
            with self.subTest(code=code): self.assertFalse(python_preflight.preflight(code)['ok'])
        self.assertTrue(python_preflight.preflight('import bpy\n_result = bpy.app.version_string')['ok'])
        self.assertTrue(python_preflight.preflight("raise Exception('must never execute')")['ok'])
        self.assertEqual(len(python_preflight.preflight('bpy.ops.object.delete()')['warnings']),1)

    def test_routing_boundaries_and_collisions(self):
        cases={
            'Add a jump Action to the existing rig.':['blender-animation'],
            'Fix shoulder weights and preserve all current clips.':['blender-rigging-skinning'],
            'Export the unchanged character as GLB and validate it in Godot.':['blender-export-validation','godot-asset-integration'],
            'Build a character blockout.':['blender-character-modeling'],
            'Create a modular building blockout with reusable wall and roof pieces.':['blender-architecture-environment'],
            'Model a house facade and preserve the current grid.':['blender-architecture-environment'],
            'Create a reusable park bench environment asset.':['blender-environment-assets'],
            'Model a street lamp and bollard family with shared proportions.':['blender-environment-assets'],
            'Build a road with curb, sidewalk and a pedestrian crossing.':['blender-roads-infrastructure'],
            'Create a curved path network with intersections and gutters.':['blender-roads-infrastructure'],
            'Build a building entrance with a connected sidewalk.':['blender-architecture-environment','blender-roads-infrastructure'],
            'Place reusable bollards along a new sidewalk.':['blender-environment-assets','blender-roads-infrastructure'],
            'Create a standalone fence panel.':['blender-environment-assets'],
            'Create a curb and gutter network.':['blender-roads-infrastructure'],
            'Model a portable dining chair and wooden crate for an interior.':['blender-props'],
            'Create a hand-held wrench prop with a usable grip pivot.':['blender-props'],
            'Model a game-ready car with correct wheelbase and wheel pivots.':['blender-vehicle-modeling'],
            'Build a motorcycle with steering-head and swingarm articulation axes.':['blender-vehicle-modeling'],
            'Model a game console with shell halves, vents, ports and shared buttons.':['blender-product-electronics-modeling'],
            'Create a microwave with a hinged door, display plane and reusable control knobs.':['blender-product-electronics-modeling'],
            'Сделай игровую приставку с крышкой, вентиляцией и одинаковыми кнопками.':['blender-product-electronics-modeling'],
            'Place a wooden crate beside a detailed game console with ports and vents.':['blender-props','blender-product-electronics-modeling'],
            'Build a vehicle and a separate removable game console device for its cabin.':['blender-vehicle-modeling','blender-product-electronics-modeling'],
            'Create a stylized tree with reusable leaf clusters and wind-ready branch pivots.':['blender-vegetation'],
            'Сделай кусты, траву и цветы с несколькими вариантами и общими кластерами листвы.':['blender-vegetation'],
            'Place grass patches and shrubs beside a new sidewalk.':['blender-roads-infrastructure','blender-vegetation'],
            'Use voxel remesh for a disposable creature sculpt blockout, then refine primary and secondary forms.':['blender-sculpting'],
            'Сделай локальный скульптинг щеки без Dyntopo и сохрани текущую топологию и веса.':['blender-sculpting'],
            'Sculpt the cheek while preserving topology and weights.':['blender-sculpting'],
            'Preserve the silhouette. Fix the weights.':['blender-rigging-skinning'],
            'Sculpt the cheek, preserve its silhouette and fix the weights.':['blender-rigging-skinning','blender-sculpting'],
            'Сохрани силуэт, затем исправь веса.':['blender-rigging-skinning'],
            'Сохрани силуэт и исправь веса.':['blender-rigging-skinning'],
            'Sculpt crash dents and chipped damage into the vehicle body while preserving wheel pivots.':['blender-vehicle-modeling','blender-sculpting'],
            'The elbow deforms badly; diagnose the cause.':['verification'],
            'Review the mesh without editing it.':['verification'],
            'Continue the asset task.':['blender-pipeline'],
            'Create chairs and tables.':['blender-props'],
            'Create toolboxes and cabinets.':['blender-props'],
            'Build curbs and sidewalks.':['blender-roads-infrastructure'],
            'Create bicycles and carts.':['blender-vehicle-modeling'],
            'Create game-ready plants.':['blender-vegetation'],
            'Create a close-view radio with ports and controls.':['blender-product-electronics-modeling'],
            'Create a decorative radio prop.':['blender-props'],
            'Create road signs beside an existing road.':['blender-environment-assets','blender-roads-infrastructure'],
            'Create a building-integrated railing.':['blender-architecture-environment'],
            'Create a path-following fence corridor.':['blender-roads-infrastructure'],
            'Create a dashboard screen integrated into a car.':['blender-vehicle-modeling'],
            'Create a tree in a planter.':['blender-environment-assets','blender-vegetation'],
            'Make a mesh-only tree with no sculpting.':['blender-vegetation'],
            'Сделай дерево без скульптинга.':['blender-vegetation'],
            'Keep sculpting the cheek.':['blender-sculpting'],
            'Preserve animation clips and fix vehicle weights.':['blender-rigging-skinning','blender-vehicle-modeling'],
            'Preserve the vehicle and then create a jump animation.':['blender-animation'],
            'Review the vehicle without editing it.':['verification'],
            'Проверь дерево без изменения геометрии.':['verification'],
            'Review the vehicle and fix its panels.':['verification','blender-vehicle-modeling'],
            'Retopologize the vehicle body without changing its silhouette.':['blender-pipeline'],
            'Сделай ретопологию скульпта, сохрани силуэт.':['blender-pipeline'],
            'Unwrap UVs and bake normal maps for the microwave; preserve its geometry.':['blender-pipeline'],
            'Исправь UV и материалы чайника, геометрию не меняй.':['blender-pipeline'],
            'Create a chair, then unwrap its UVs.':['blender-pipeline','blender-props'],
        }
        for prompt,expected in cases.items():
            with self.subTest(prompt=prompt): self.assertEqual(mcp_runtime.route_task(prompt),expected)
        for name in read_blender_skill.SPECIALISTS:
            self.assertEqual(mcp_runtime.route_task(name),[name])
            result=mcp_runtime.context(check.ROOT,name)
            self.assertTrue(result['ok']); self.assertIn('SOURCE: docs/foundation.md',result['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-architecture-environment'),['blender-architecture-environment'])
        architecture=mcp_runtime.context(check.ROOT,'blender-architecture-environment')
        self.assertTrue(architecture['ok']); self.assertIn('SOURCE: skills/blender-architecture-environment/SKILL.md',architecture['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-environment-assets'),['blender-environment-assets'])
        environment=mcp_runtime.context(check.ROOT,'blender-environment-assets')
        self.assertTrue(environment['ok']); self.assertIn('SOURCE: skills/blender-environment-assets/SKILL.md',environment['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-roads-infrastructure'),['blender-roads-infrastructure'])
        roads=mcp_runtime.context(check.ROOT,'blender-roads-infrastructure')
        self.assertTrue(roads['ok']); self.assertIn('SOURCE: skills/blender-roads-infrastructure/SKILL.md',roads['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-props'),['blender-props'])
        props=mcp_runtime.context(check.ROOT,'blender-props')
        self.assertTrue(props['ok']); self.assertIn('SOURCE: skills/blender-props/SKILL.md',props['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-vehicle-modeling'),['blender-vehicle-modeling'])
        vehicle=mcp_runtime.context(check.ROOT,'blender-vehicle-modeling')
        self.assertTrue(vehicle['ok']); self.assertIn('SOURCE: skills/blender-vehicle-modeling/SKILL.md',vehicle['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-product-electronics-modeling'),['blender-product-electronics-modeling'])
        product=mcp_runtime.context(check.ROOT,'blender-product-electronics-modeling')
        self.assertTrue(product['ok']); self.assertIn('SOURCE: skills/blender-product-electronics-modeling/SKILL.md',product['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-vegetation'),['blender-vegetation'])
        vegetation=mcp_runtime.context(check.ROOT,'blender-vegetation')
        self.assertTrue(vegetation['ok']); self.assertIn('SOURCE: skills/blender-vegetation/SKILL.md',vegetation['skills'][0]['content'])
        self.assertEqual(mcp_runtime.route_task('blender-sculpting'),['blender-sculpting'])
        sculpting=mcp_runtime.context(check.ROOT,'blender-sculpting')
        self.assertTrue(sculpting['ok']); self.assertIn('SOURCE: skills/blender-sculpting/SKILL.md',sculpting['skills'][0]['content'])
        legacy_sculpt=read_blender_skill.render(check.ROOT,'Blender_Organic_Sculpting_SKILL')
        self.assertIn('SOURCE: skills/blender-sculpting/SKILL.md',legacy_sculpt)
        self.assertNotIn('SOURCE: skills/blender-pipeline/references/sculpting.md',legacy_sculpt)
        self.assertFalse(mcp_runtime.context(check.ROOT,'blender-animation',5)['ok'])

    def test_stage_context_loads_existing_procedures_without_modeling(self):
        cases={
            'Retopologize the vehicle body without changing its silhouette.':['retopology'],
            'Сделай ретопологию скульпта, сохрани силуэт.':['retopology'],
            'Unwrap UVs and bake normal maps for the microwave; preserve its geometry.':['surfaces'],
            'Исправь UV и материалы чайника, геометрию не меняй.':['surfaces'],
            'Retopologize the car and unwrap UVs.':['retopology','surfaces'],
        }
        for prompt,procedures in cases.items():
            with self.subTest(prompt=prompt):
                result=mcp_runtime.context(check.ROOT,prompt)
                self.assertTrue(result['ok'])
                self.assertEqual(result['routing']['owners'],['blender-pipeline'])
                self.assertEqual(result['routing']['procedures'],procedures)
                content=result['skills'][0]['content']
                for procedure,path in mcp_runtime.PROCEDURES.items():
                    if procedure in procedures:
                        self.assertIn('SOURCE: '+path,content)
                        self.assertIn((check.ROOT/path).read_text(),content)
                    else: self.assertNotIn('SOURCE: '+path,content)
        review=mcp_runtime.context(check.ROOT,'Review the vehicle without editing it.')
        self.assertEqual(review['routing']['owners'],['verification'])
        self.assertNotIn('SOURCE: skills/blender-vehicle-modeling/SKILL.md',review['skills'][0]['content'])
        creation=mcp_runtime.context(check.ROOT,'Create a chair, then unwrap its UVs.',100000)
        self.assertTrue(creation['ok'])
        self.assertEqual(creation['routing']['owners'],['blender-pipeline','blender-props'])
        # A warm MCP server may retain the reader's original two-argument function.
        original_render=read_blender_skill.render
        def cached_reader(root,owner): return original_render(root,owner)
        with patch.object(mcp_runtime,'render',side_effect=cached_reader):
            warm=mcp_runtime.context(check.ROOT,'Unwrap the vehicle UVs.')
        self.assertTrue(warm['ok'])
        self.assertEqual(warm['routing']['procedures'],['surfaces'])

    def test_procedure_render_is_bounded_and_legacy_compatibility_is_unchanged(self):
        with self.assertRaises(ValueError):
            mcp_runtime.render_context(check.ROOT,'blender-pipeline',['../../outside'])
        legacy=read_blender_skill.render(check.ROOT,'Blender_Retopology_Deformation_SKILL')
        self.assertIn('SOURCE: '+mcp_runtime.PROCEDURES['retopology'],legacy)
        canonical=read_blender_skill.render(check.ROOT,'blender-pipeline')
        self.assertNotIn('SOURCE: '+mcp_runtime.PROCEDURES['surfaces'],canonical)

    def test_legacy_combined_route_resolves_all_replacements(self):
        context=read_blender_skill.render(check.ROOT,'Blender_Character_Rigging_Animation_Godot_SKILL')
        for name in read_blender_skill.SPECIALISTS:
            self.assertIn('SOURCE: skills/'+name+'/SKILL.md',context)
        self.assertEqual(context.count('SOURCE: docs/foundation.md'),1)

    def test_router_detects_changed_context_without_editing_router_body(self):
        alias='Blender_Character_Modeling_SKILL'
        first=read_blender_skill.router(check.ROOT,alias)
        with patch.object(read_blender_skill,'render',return_value='changed canonical context'):
            second=read_blender_skill.router(check.ROOT,alias)
        self.assertNotEqual(first,second)

    def test_sync_rejects_stale_or_duplicate_entries_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); sync_blender.generate(root)
            manifest=root/'skills/PIPELINE_MANIFEST.json'; data=json.loads(manifest.read_text()); data['skills'].append(data['skills'][0])
            manifest.write_text(json.dumps(data))
            with patch.object(Path,'write_bytes',side_effect=AssertionError('mutation before rejection')):
                with self.assertRaises(check.Violation): sync_blender.generate(root)

    def test_nested_duplicate_router_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); sync_blender.generate(root)
            extra=root/'skills/nested/Blender_Character_Modeling_SKILL/SKILL.md'
            extra.parent.mkdir(parents=True); extra.write_text('duplicate')
            with self.assertRaises(check.Violation): sync_blender.generate(root)

    def test_stale_connector_catalog_is_not_live_pass(self):
        result=mcp_deployment.compare_catalog(['read_skill','capture_viewport'],['read_skill'])
        self.assertEqual(result['status'],'WARN'); self.assertEqual(result['missing'],['capture_viewport'])

    def test_export_comparison_accepts_representation_and_catches_regressions(self):
        source=snapshot(); imported=copy.deepcopy(source)
        info=dict(bounds=dict(min=[0,0,0],max=[1,1,1]))
        gltf=dict(animations=[dict(name='Wave',channels=[dict(start=0,end=1)])],materials=['Mat'],skins=[])
        imported['objects'][0]['geometry']['vertices']=12
        result=export_validate.compare(source,imported,info,info,gltf)
        self.assertEqual(result['status'],'STRUCTURAL PASS')
        self.assertEqual(result['semantic_review'],'REVIEW REQUIRED')
        moved=dict(bounds=dict(min=[0,0,0],max=[2,1,1]))
        self.assertEqual(export_validate.compare(source,imported,info,moved,gltf)['status'],'FAIL')
        imported['objects'][0]['materials']=[]
        self.assertEqual(export_validate.compare(source,imported,info,info,gltf)['status'],'FAIL')
        imported=copy.deepcopy(source); gltf['animations']=[]
        self.assertEqual(export_validate.compare(source,imported,info,info,gltf)['status'],'FAIL')

    def test_glb_rejects_broken_material_texture(self):
        doc,binary=glb_inspect.parse(glb())
        doc['materials']=[dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'bad.glb'; path.write_bytes(glb(doc,binary))
            with self.assertRaisesRegex(ValueError,'baseColorTexture'): glb_inspect.inspect(path)

    def test_glb_valid_triangle_and_bad_container(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'mesh.glb'; path.write_bytes(glb())
            self.assertEqual(glb_inspect.inspect(path)['triangles'],1)
            for raw in [b'',glb()[:-1],b'BAD!'+glb()[4:]]:
                path.write_bytes(raw)
                with self.assertRaises(ValueError): glb_inspect.inspect(path)

    def test_glb_rejects_range_cycle_missing_skin_and_nonfinite(self):
        doc,binary=glb_inspect.parse(glb())
        variants=[]
        d=copy.deepcopy(doc); d['accessors'][0]['count']=4; variants.append((d,binary))
        d=copy.deepcopy(doc); d['nodes'][0]['children']=[0]; variants.append((d,binary))
        d=copy.deepcopy(doc); d['nodes'][0]['skin']=0; variants.append((d,binary))
        d=copy.deepcopy(doc); d['skins']=[dict(joints=[0])]; d['nodes'][0]['skin']=0; variants.append((d,binary))
        d=copy.deepcopy(doc); d['accessors'][0]['sparse']={}; variants.append((d,binary))
        variants.append((doc,struct.pack('<9f',float('nan'),0,0,1,0,0,0,1,0)))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'bad.glb'
            for d,b in variants:
                path.write_bytes(glb(d,b))
                with self.assertRaises(ValueError): glb_inspect.inspect(path)

    def pointer_glb(self, pointer='/materials/0/emissiveFactor', width='VEC3', used=True):
        """Mesh + material animated through KHR_animation_pointer (no node target)."""
        n={'VEC3':3,'SCALAR':1,'VEC4':4}[width]
        binary=struct.pack('<9f',0,0,0,1,0,0,0,1,0)+struct.pack('<2f',0,1)+struct.pack(f'<{2*n}f',*([.5]*n+[1]*n))
        doc=dict(asset=dict(version='2.0'),buffers=[dict(byteLength=len(binary))],
                 bufferViews=[dict(buffer=0,byteLength=36),dict(buffer=0,byteOffset=36,byteLength=8),dict(buffer=0,byteOffset=44,byteLength=8*n)],
                 accessors=[dict(bufferView=0,componentType=5126,count=3,type='VEC3'),dict(bufferView=1,componentType=5126,count=2,type='SCALAR'),
                            dict(bufferView=2,componentType=5126,count=2,type=width)],
                 materials=[dict(name='Core',emissiveFactor=[.5,.5,.5])],
                 meshes=[dict(primitives=[dict(attributes=dict(POSITION=0),material=0)])],nodes=[dict(mesh=0,name='Glass')],scenes=[dict(nodes=[0])],scene=0,
                 animations=[dict(name='Overheat',samplers=[dict(input=1,output=2)],
                                  channels=[dict(sampler=0,target=dict(path='pointer',extensions=dict(KHR_animation_pointer=dict(pointer=pointer))))])])
        if used: doc['extensionsUsed']=['KHR_animation_pointer']
        return glb(doc,binary)

    def test_glb_accepts_material_pointer_animation(self):
        cases=[('/materials/0/emissiveFactor','VEC3','emissiveFactor'),
               ('/materials/0/pbrMetallicRoughness/baseColorFactor','VEC4','baseColorFactor'),
               ('/materials/0/extensions/KHR_materials_emissive_strength/emissiveStrength','SCALAR','emissiveStrength'),
               ('/nodes/0/rotation','VEC4','rotation')]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'ptr.glb'
            for pointer,width,leaf in cases:
                with self.subTest(pointer=pointer):
                    path.write_bytes(self.pointer_glb(pointer,width))
                    channel=glb_inspect.inspect(path)['animations'][0]['channels'][0]
                    self.assertEqual(channel['path'],'pointer'); self.assertEqual(channel['pointer'],pointer)
                    self.assertTrue(channel['target'].endswith(leaf)); self.assertEqual((channel['start'],channel['end']),(0,1))

    def test_pointer_lights_cameras_and_cutoff(self):
        doc = dict(extensions=dict(KHR_lights_punctual=dict(lights=[dict(name="Key")])),
                   cameras=[dict(name="Main")], materials=[dict(name="Surface")])
        for prefix, leaves in (("/extensions/KHR_lights_punctual/lights/0/",
                                ["color", "intensity", "range", "spot/innerConeAngle", "spot/outerConeAngle"]),
                               ("/cameras/0/perspective/", ["yfov", "znear", "zfar"]),
                               ("/materials/0/", ["alphaCutoff"])):
            for leaf in leaves:
                with self.subTest(path=prefix + leaf):
                    label, width = glb_inspect.resolve_pointer(doc, prefix + leaf)
                    self.assertTrue(label.endswith(leaf.split("/")[-1]))
                    self.assertEqual(width, 3 if leaf == "color" else 1)
        with self.assertRaises(ValueError):
            glb_inspect.resolve_pointer(doc, "/extensions/KHR_lights_punctual/lights/1/range")

    def test_malformed_primitives(self):
        doc, binary = glb_inspect.parse(glb())
        with tempfile.TemporaryDirectory() as work:
            for primitives in ("bad", ["bad"], [{"attributes": "POSITION"}]):
                doc["meshes"][0]["primitives"] = primitives
                path = Path(work) / "bad.glb"
                path.write_bytes(glb(doc, binary))
                with self.assertRaises(ValueError):
                    glb_inspect.inspect(path)

    def test_glb_rejects_bad_pointer_animation(self):
        bad=[dict(pointer='/materials/3/emissiveFactor'),dict(pointer='/materials/0/emissiveFactor',width='SCALAR'),
             dict(pointer='/materials/0/alphaCutoffX'),dict(pointer='materials/0/emissiveFactor'),dict(used=False)]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'ptr.glb'
            for kwargs in bad:
                with self.subTest(**kwargs):
                    path.write_bytes(self.pointer_glb(**kwargs))
                    with self.assertRaises(ValueError): glb_inspect.inspect(path)


if __name__=='__main__': unittest.main()
