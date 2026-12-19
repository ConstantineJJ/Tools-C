"""Canonical, provider-neutral routing/context helpers for the integration adapter."""
import hashlib
import json
from pathlib import Path
import re
import runpy

from validation_core import ROOT, catalog, read_json, existing, resolve_identifier
from read_blender_skill import render


PROCEDURES = {
    'retopology': 'skills/blender-pipeline/references/retopology.md',
    'surfaces': 'skills/blender-pipeline/references/surfaces.md',
}
CHARACTER_OWNERS = {'blender-character-modeling', 'blender-anime-character-modeling'}
CHARACTER_GATES = 'skills/blender-character-modeling/references/workflow-gates.md'
DUAL_REVIEW = 'skills/verification/references/dual-verification.md'


def artistic_review_route(task):
    return bool(re.search(r'\bartistic[_ ]review\b|\bartistic\s+critic\b|художествен\w*\s+(?:проверк|ревью|критик)|независим\w*\s+художествен',task.lower()))


def assembly_fit_route(task):
    """Read-only FIT_INTEGRATION diagnosis: parts that look pasted on, foreign or poorly fitted."""
    query = task.lower()
    return bool(re.search(
        r'\bblender-assembly-fit\b|\bfit[_ ]integration\b|\bassembly[- ](?:fit|coherence|integration)\b|'
        r'\bpasted[- ]on\b|\bout\s+of\s+place\b|\bforeign[- ]looking\b|'
        r'\b(?:look|looks|looking)\s+(?:\w+\s+){0,2}(?:pasted|glued|stuck\s+on|tacked\s+on|foreign|disconnected|bolted\s+on)\b|'
        r'\b(?:does\s*n[o\']t|do\s+not|doesn\'t)\s+(?:fit|belong)\b|\bpoorly\s+(?:fitted|integrated|attached|seated)\b|'
        r'колес\w*[^.;]*не касается (?:земл|поверхност)|посадк\w*\s+(?:\w+\s+){0,2}детал|чужеродн|не\s+вписыва|(?:при|на)клеен|(?:при|на)леплен|'
        r'интеграци\w*\s+(?:\w+\s+){0,2}(?:детал|част|компонент)|(?:детал|част|компонент)\w*\s+(?:\w+\s+){0,3}не\s+(?:сидят|держ)',
        query))


def render_context(root, owner, procedures=(), *, task=""):
    reader = runpy.run_path(str(Path(__file__).with_name('read_blender_skill.py')))
    paths = reader['document_paths'](root, owner, task=task)
    return _render_paths(root, paths, procedures)


def _render_paths(root, paths, procedures):
    """Use the same ordered inventory for single-owner and batched reads."""
    for procedure in procedures:
        if procedure not in PROCEDURES:
            raise ValueError(f'Unknown Blender procedure: {procedure}')
        paths.append(PROCEDURES[procedure])
        if procedure == 'retopology':
            paths.append('skills/blender-pipeline/references/techniques/deformation-checks.md')
    return "\n\n".join(f"SOURCE: {path}\n\n{existing(root,path).read_text(encoding='utf-8')}"
                       for path in dict.fromkeys(paths))


def resolve_root(project):
    import os
    config=read_json(Path(project)/'.tooling/config.json')
    value=os.environ.get('TOOLS_C_ROOT') or config['tools_root']
    root=Path(value)
    if not root.is_absolute(): root=Path(project)/root
    root=root.resolve(strict=True)
    catalog(root)
    return root


# Postposed exclusions are bounded to lists of stages. Preserve adjacent
# positive instructions, including a later, separately requested export.
_STAGE_NOUN = (r"(?:риг(?:гинг)?|анимаци[яию]|экспорт(?:\s+(?:в\s+)?\.?gl(?:b|tf))?|"
               r"запуск(?:\s+игры)?|rig(?:ging)?|animation|export|game\s+launch)")
_EXCLUDED_STAGES = re.compile(
    rf"\b{_STAGE_NOUN}(?:(?:\s*,\s*(?:(?:и|and)\s+)?|\s+(?:и|или|and|or)\s+){_STAGE_NOUN})*"
    r"\s+(?:не\s+(?:нуж(?:ны|на|ен|но)|требу(?:ется|ются))|(?:is|are)\s+not\s+(?:needed|required))\b", re.I)


def diorama_creation(query):
    return bool(re.search(
        r"\b(?:create|build|make|model|recreate|reconstruct)\s+(?:(?:a|the|an|3d|new|editable)\s+)*diorama\b|"
        r"\b(?:воссозда|созда|сдела|смодел|постро)\w*\s+(?:в\s+(?:blender|блендере)\s+)?"
        r"(?:(?:3d|новую|объ[её]мную|редактируемую)\s+)*диорам[уы]\b", query))


def action_query(task):
    """Bounded clause filtering for suggestions, never an authorization decision."""
    task = re.sub(r'\b(?:сделай|сделать|проведи|провести)\s+(?=ревью|аудит|обзор|проверк)', '', task.strip().lower())
    task = _EXCLUDED_STAGES.sub(" ", task)
    def trailing_preservation(match):
        clause = match.group(1)
        preserve = re.search(r'\bсохран(?:ить|и|ять)\s*$', clause)
        action = re.search(r'исправ|поправ|созда|модел|развер|запек|экспорт|добав|перенес', clause)
        return '' if preserve and not action else match.group(0)
    task = re.sub(r'[,;]([^,;.\n]*)', trailing_preservation, task)
    return re.sub(
        r'(?:\b(?:preserve|preserving|keeping|keep(?!\s+(?:sculpting|modeling|working)\b)|without|no(?!\s+\w+[^.;\n]*\bis\s+broken\b)|skip|don[\'’]t|do\s+not)\b|'
        r'\b(?:сохрани(?:ть)?|не\s+меняя|без|кроме|не\s+(?:\w+(?:й|йте|ть)|созда\w*|модел\w*))\b)'
        r'[^.;\n]*?(?=[.;\n]|\b(?:but|then)\b|\band\s+(?:create|repair|edit|fix|build|rebind|model|sculpt|unwrap|bake|export|review|add|polish|refine|improve|transfer|project|extract|crop)\b|'
        r'\b(?:а|но|затем|потом)\b|\bи\s+(?:созда|сдела|исправ|поправ|перепривяз|развер|запек|экспорт|добав|улучш|перенес|спроецир|выреж)|$)',
        '', task.strip().lower())


def polishing_route(query):
    """Late finishing intent; sculpted damage remains with the shape owner."""
    # Explicit later finishing remains a separate stage in mixed sculpt requests.
    clauses = re.split(r'[.;\n]|\b(?:then|and\s+(?:add|polish|refine))\b|\b(?:затем|потом|и\s+(?:добав\w*|улучш\w*))\b', query)
    if len(clauses) > 1:
        return any(polishing_route(clause) for clause in clauses if clause.strip())
    if surface_transfer_route(query):
        return False
    named = re.search(r'\bpost[- ]?effects?\b|\bpolishing\b|постэффект|финишн\w*\s+(?:отделк|доработ|материал)|финальн\w*\s+(?:отделк|материал)', query)
    finish = re.search(r'\b(?:weathering|grime|dirt|scuffs?|scratches?|chipped\s+paint|peeling\s+paint|rust|emission|emissive|glow|bloom)\b|гряз|пот[её]ртост|царапин|шелуш|облез|ржавчин|свечени|эмисси', query)
    surface = re.search(r'\b(?:surface\s+cracks?|texture\w*\s+cracks?|material\s+refinement|(?:refine|improve)\s+(?:(?:the|existing)\s+)*(?:materials?|textures?))\b|\bpolish\b[^.;\n]*\b(?:materials?|textures?|surface|finish)\b|поверхностн\w*\s+трещин|улучш\w*\s+(?:материал|текстур)', query)
    sculpt = re.search(r'\b(?:sculpt|sculpting|sculpted|dyntopo|voxel\s+remesh|multires)\b|скульпт|ремеш|динтопо|мультирез', query)
    return bool(named or ((surface or finish) and not sculpt))


def surface_transfer_route(query):
    """Source artwork reuse intent; asset nouns alone do not start geometry."""
    if re.search(r'\breference\s+surface\s+transfer\b|перенос\w*\s+(?:рисунк|график)\w*\s+с\s+референс', query):
        return True
    source = re.search(r'\b(?:reference|source|photo|photograph|image|crop)\b|референс|исходн|фото|изображени', query)
    action = re.search(r'\b(?:transfer|project|reuse|extract|crop|decal)\b|перенес|перенос|спроецир|выреж|вырез|извле', query)
    graphic = re.search(r'\b(?:face|eyes?|iris|logos?|markings?|prints?|tattoos?|panels?|scales?|graffiti|wear|patterns?|artwork|graphics?|textures?|decals?)\b|лиц|глаз|радужк|логотип|маркировк|принт|тату|панел|шкал|граффити|пот[её]ртост|узор|рисунк|рисунок|график|текстур|декал', query)
    return bool(source and action and graphic)


def procedure_routes(query):
    procedures=[]
    if re.search(r'\b(?:retopolog(?:y|ize|ise|izing|ising)|retopo)\b|ретополог|(?:repair|fix|rebuild|edit).*\b(?:edge\s+flow|mesh\s+topology)\b',query):
        procedures.append('retopology')
    foundation = re.search(r'\b(?:unwrap|uvs?)\b|\bbak(?:e|ing)\b[^.;\n]*(?:normal|ao|map|texture)|разв[её]рт|запек.*(?:нормал|карт)', query)
    material = re.search(r'\b(?:textur(?:e|es|ing)|pbr|materials?)\b|материал|текстур', query)
    if foundation or (material and not polishing_route(query) and not surface_transfer_route(query)):
        procedures.append('surfaces')
    return procedures


def anime_modeling_route(query):
    """Style-specific geometry intent; existing asset style does not own other stages."""
    if not re.search(r'\b(?:anime|manga)\b|аниме|манга|кошко(?:девуш|тян)|котодевуш', query):
        return False
    create = re.search(
        r'\b(?:create|build|make|model|remodel)\s+'
        r'(?:(?:an?|the|new|full-body|chibi|anime|manga|stylized|male|female|human)\s+)*'
        r'(?:character|humanoid|avatar|person|head|face|body|hair|hairstyle)\b|'
        r'(?:созда|сдела|смодел|передел)\w*\s+'
        r'(?:(?:нов\w*|аниме|манга|чиби|стилизованн\w*)\s+)*'
        r'(?:персонаж|гуманоид|аватар|девуш|голов|лиц|прич[её]ск|волос|кошкодевуш|кошкотян|котодевуш)\w*', query)
    # A scene-creation verb can govern an asset list after a colon or conjunction.
    # Stage-only/read-only requests return before domain routing; preserve clauses
    # have already been removed. Mere style or character mentions still do not edit.
    scene_creation = re.search(r'(?:созда|сдела|смодел|постро)\w*[^.;\n]*(?:диорам|сцен\w*\s*:)[^.;\n]*(?:аниме|кошкодевуш|кошкотян|котодевуш)', query)
    revise = re.search(
        r'\b(?:remodel|blockout)\b|'
        r'\b(?:adjust|change|fix|repair|edit|refine|improve)\s+'
        r'(?:(?:the|this|an?|existing|anime|manga|character|humanoid)\s+)*'
        r"(?:head|face|body|hair|hairstyle|proportions?|silhouette|geometry)\b|"
        r'(?:исправ|измени|поправ|передел|улучш)\w*\s+'
        r'(?:(?:аниме|манга|текущ\w*|эт\w*)\s+)*'
        r'(?:пропорц|силуэт|геометр|лиц|голов|волос|прич[её]ск)\w*|блокаут|'
        r'(?:сглад|смягч|довед)\w*\s+(?:основн\w*\s+)?(?:форм|геометр|силуэт)\w*', query)
    return bool(create or revise or scene_creation or re.search(r"исправ\w* .*пятн\w* .*лиц", query))


def primary_geometry_revision(query):
    return bool(re.search(
        r'\b(?:revise|change|fix|repair|edit|refine|improve|remodel|rebuild)\s+'
        r'(?:(?:the|this|existing|robot|mech|character|primary|body|major)\s+)*'
        r'(?:geometry|silhouette|proportions?|construction|joint\s+axes|armor\s+shape)\b|'
        r'(?:исправ|измени|поправ|улучш|передел|перестро)\w*\s+'
        r'(?:(?:основн\w*|текущ\w*|эт\w*|робот\w*|мех\w*)\s+)*'
        r'(?:геометр|силуэт|пропорц|конструкц|оси\s+шарнир)', query))


def geometry_intent(query):
    """Creation or explicit primary-shape revision, not surface finishing."""
    return bool(diorama_creation(query) or re.search(
        r'\b(?:create|build|make|model|remodel|rebuild|redesign|rework|overhaul|blockout)\b|'
        r'(?:созда|сдела|смодел|постро|перестро|передел|переработ)\w*|блокаут', query) or primary_geometry_revision(query))


def weapon_module_route(query):
    """Weapon/turret-head geometry; a weapon noun alone does not authorize edits."""
    domain = re.search(
        r'\b(?:weapons?|guns?|cannons?|turrets?|blasters?|rifles?|pistols?|shotguns?|launchers?|'
        r'flamethrowers?|mortars?|miniguns?|gatling|railguns?|lasers?|plasma\s+(?:cannon|gun|weapon|thrower))\b|'
        r'\bweapon\s+modules?\b|оружи|пушк|турел|бластер|винтовк|пистолет|дробовик|пул[её]м[её]т|миниган|'
        r'огнем[её]т|мином[её]т|ракетниц|ракетом[её]т|гранатом[её]т|рельсотрон|\bлазер\w*|плазмом[её]т|'
        r'плазменн\w*\s+(?:пушк|оруж|модул)', query)
    return bool(domain and geometry_intent(query) and not re.search(
        r"^\s*(?:review|export|inspect|проверь|экспортируй)\b", query))


def robot_modeling_route(query):
    domain = re.search(r'\b(?:robots?|mechs?|manipulators?|robotic\s+arms?|articulated\s+mechanisms?)\b|'
                       r'робот|\bмех(?:а|и|ов|у|ом)?\b|манипулятор|сочлен[её]нн\w*\s+механизм', query)
    create = re.search(
        r'\b(?:create|build|make|model|remodel|rebuild)\s+'
        r'(?:(?:an?|the|existing|new|hard-surface|humanoid|biped|articulated|mechanical|light|reconnaissance|scout|spherical|long-legged)\s+)*'
        r'(?:robots?|mechs?|manipulators?|robotic\s+arms?|articulated\s+mechanisms?)\b|'
        r'(?:созда|сдела|смодел|постро|передел|перестро)\w*\s+'
        r'(?:(?:модель|[а-яё]+(?:ого|ую|ый|ий|ой|ые|ое|ных|ный|кого))\s+)*'
        r'(?:робот|мех\w*|манипулятор|механизм)', query)
    return bool(domain and (create or diorama_creation(query) or primary_geometry_revision(query) or re.search(r'\bblockout\b|блокаут',query)))


def destruction_route(query):
    """Breakable-asset preparation, not cosmetic damage or a delivered state name."""
    clauses = re.split(r'[.;\n]|\b(?:then|and|затем|потом|и)\b', query)
    if len(clauses) > 1:
        return any(destruction_route(clause) for clause in clauses if clause.strip())
    stage_only = re.search(
        r'\b(?:create|make|build|author)\s+(?:(?:a|an|the|new|collapse|fracture|destruction)\s+)*'
        r'(?:uvs?|materials?|textures?|animations?|actions?|clips?|rig|armature)\b|'
        r'(?:созда|сдела)\w*\s+(?:анимац|материал|текстур|разв[её]ртк|риг\b)', query)
    if stage_only and not re.search(r'\b(?:prepare|segment|split)\b|подготов|раздел', query):
        return False
    direct = re.search(r'\b(?:destruction\s+planning|fracturing|pre[- ]fracturing|shattering)\b|'
                       r'^\s*(?:please\s+)?(?:fracture|pre[- ]fracture|shatter)\b|'
                       r'\bbreak\b[^.;\n]*\b(?:into|apart)\b|'
                       r'\b(?:разбей|расколи|разрушь|раздроби|фрагментируй)\b', query)
    subject = re.search(r'\b(?:destructible|destruction|breakable|fracture|shards?|fragments?)\b|'
                        r'разруша|разрушени|осколк|обломк|фрагмент\w*\s+разруш', query)
    prepare = re.search(r'\b(?:prepare|create|build|make|model|segment|split|author)\b|'
                        r'подготов|созда|сдела|смодел|раздел|сегментир', query)
    return bool(direct or subject and prepare)


def imported_asset_recovery_route(query):
    """Existing-asset repairs; supplier/asset nouns alone do not start recovery."""
    # "отдельно редактируемыми" and "separately editable" describe
    # editability. Retain real imperatives such as "отдели" and "separate".
    query = re.sub(r"\bотдельн\w*|\bseparate(?=\s+editable\b)", "", query)
    source = re.search(
        r'\b(?:imported|supplied|existing|selected|third[- ]party|scanned|scan|tripo|meshy)\b|'
        r'импортир|загруженн|готов\w*\s+модел|существующ|выделенн|скан\w*', query)
    mesh = re.search(r'\b(?:mesh|model|asset|blender|scan)\b|меш|модел|ассет|блендер', query)
    action = re.search(
        r'\b(?:repair|fix|recover|restore|clean|weld|merge|fill|close|patch|separate|split|segment|detach|extract|retexture|unwrap|repack)\b|'
        r'исправ|поправ|почин|восстанов|очист|свари|сварить|завари|заварить|сшей|сшить|закрой|закрыть|задел|залат|'
        r'раздел|сегментир|отдел|выдели|выреж|ретекстур|перетекстур|разверн|перепак', query)
    problem = re.search(
        r'\b(?:geometry|topology|holes?|gaps?|seams?|vertices|normals?|uvs?|textures?|retexture|materials?|mesh\s+errors?)\b|'
        r'геометр|тополог|дыр|отверсти|щел|шов|швы|вершин|нормал|разв[её]ртк|текстур|материал', query)
    separation = re.search(r'\b(?:separate|split|segment|detach|extract)\b|раздел|сегментир|отдел|выреж', query)
    generic = re.search(
        r'\b(?:repair|fix|recover|restore|clean\s+up)\s+(?:(?:the|this|that|an?|my|imported|supplied|existing|selected|damaged|broken|third-party|tripo|meshy|3d)\s+)*(?:model|asset|mesh|scan)\b|'
        r'(?:исправ|поправ|почин|восстанов|очист)\w*\s+(?:(?:эт\w*|мо\w*|импортированн\w*|готов\w*|загруженн\w*|поврежд[её]нн\w*|3d)\s+)*(?:модел|ассет|меш|скан)', query)
    return bool(action and (source and (problem or separation or generic) or mesh and (separation or problem)))


def _geometry_terms(query):
    """Keep roof and ramp nouns scoped to their own clause."""
    clauses = re.split(r"[.;\n]", query)
    for i, clause in enumerate(clauses):
        if re.search(r"\b(?:cars?|trucks?|vehicles?|tanks?|buggy|машин(?!ист)|автомоб|грузовик|танк|багги|бронев)", clause):
            clause = re.sub(r"\broofs?\b|\bкрыш\w*", "", clause)
        if not geometry_intent(clause) and not re.search(r"\b(?:edit|repair|fix)\b|исправ|поправ|измени", clause):
            clause = re.sub(r"\bramps?\b|\b(?:рамп|съезд)\w*", "", clause)
        clauses[i] = clause
    return " ".join(clauses)


def godot_routes(query):
    """Route Godot work to its owners; a bare mention keeps the asset owner."""
    if not re.search(r'godot|годот|gdscript|\btscn\b', query):
        if re.search(r"\bheadless run\b.*\baction\b", query):
            return ["godot-runtime-evidence"]
        if re.search(r"\binput action\b.*\bphysics layer", query):
            return ["godot-gameplay-implementation"]
        if re.search(r"\breimport\b.*\b(?:wrapper|scene ownership)\b", query):
            return ["godot-project"]
        return []
    gameplay=re.search(r'\bgdscript\b|\b(?:input\s*(?:actions?|map)|signals?|gameplay|mechanics?|jump|dash|autoloads?|(?:collision|physics)\s+layers?|player\s+(?:controller|movement|script))\b|геймплей|механик|прыж|скрипт|сигнал|сло[йяе]\w*\s+(?:физик|коллиз)|input\s*action',query)
    evidence=re.search(r'\b(?:headless|parse\s+gate|scenario|smoke\s+test|runtime|playtest|capture|frames?|screenshots?|write-movie)\b|рантайм|сценари|скриншот|кадр|снимк|без\s+окна',query)
    gameplay = gameplay or re.search(r"ручн\w* тормоз|двойн\w* нажати|управлени|автозагруз", query)
    evidence = evidence or re.search(r"переворачива|опрокидыв|no scripts?.*broken|unused scripts?", query)
    project = re.search(r"\b(?:ui|menus?|main scene|project settings|scene ownership|shared (?:godot )?resource)\b|меню|главн\w+ сцен|настройк\w* проект|автозагруз|структур\w* сцен", query)
    if project and not (gameplay or evidence):
        return ["godot-project"]
    if gameplay or evidence:
        query = re.sub(r"\banimations?\b|анимац\w*", "", query)
    asset=re.search(r'\b(?:glb|gltf|import(?:ed|s)?|skeleton|materials?|animations?|playback|assets?)\b|импорт|ассет|скелет|материал|анимац',query)
    routes=[]
    if gameplay and not (asset and not re.search(r'\bgdscript\b|скрипт',query)): routes.append('godot-gameplay-implementation')
    if evidence: routes.append('godot-runtime-evidence')
    if asset or not routes: routes.append('godot-asset-integration')
    return routes


def _route_task(task):
    query=task.strip().lower()
    if artistic_review_route(action_query(query)):
        return ['verification']
    query=action_query(query)
    explicit=re.findall(r'\b(?:visual-reference-reconstruction|blender-(?:imported-asset-recovery|reference-surface-transfer|robot-mechanism-modeling|weapon-module|anime-character-modeling|posteffects-polishing|rigging-skinning|animation|export-validation|character-modeling|architecture-environment|environment-assets|roads-infrastructure|props|destruction-assets|vehicle-modeling|product-electronics-modeling|vegetation|sculpting)|godot-(?:asset-integration|gameplay-implementation|runtime-evidence))\b',query)
    unclear = re.search(r'(?:причин\w*\s+неясн|выглядит\s+плохо|animation\s+looks\s+(?:bad|wrong)|cause\s+(?:is\s+)?unclear)', query)
    reviewing=bool(unclear or re.search(r'\b(?:review|inspect|audit|diagnose)\b|ревью|аудит|обзор|проверк|проверь|проверить|осмотр',query))
    preparing_destruction = destruction_route(query) and bool(re.search(
        r'\b(?:prepare|segment|split|fracture|shatter)\b|подготов|раздел|разбей|расколи|разрушь', query))
    if reviewing and not preparing_destruction and not imported_asset_recovery_route(query) and not re.search(r'\b(?:create|build|model|remodel|redesign|rework|fix|repair|edit|sculpt|unwrap|bake|export|retopologize|add|polish|refine|improve|import)\b|(?:^|[.;\n]|\bthen\b|\band\b)\s*(?:transfer|project|crop|extract)\b|созда|сдела|смодел|передел|переработ|исправ|поправ|запек|экспорт|ретополог|добав|улучш|перенес|спроецир|выреж|импортир',query):
        # A Godot parse/runtime review keeps its evidence owner next to verification.
        return ['verification']+[r for r in godot_routes(query) if r=='godot-runtime-evidence']
    if explicit: return list(dict.fromkeys(explicit))
    # Conservative assistance, not an authorization classifier. Bare character/mesh/rig
    # mentions do not grant modeling or rig-edit ownership.
    procedures=procedure_routes(query)
    polishing=polishing_route(query)
    transfer=surface_transfer_route(query)
    recovery=imported_asset_recovery_route(query) and not destruction_route(query)
    routes=['verification'] if reviewing else []
    if recovery: routes.append('blender-imported-asset-recovery')
    if transfer: routes.append('blender-reference-surface-transfer')
    if procedures and not recovery: routes.append('blender-pipeline')
    if polishing and not recovery: routes.append('blender-posteffects-polishing')
    if re.search(r'export|round.trip|экспорт',query) or not recovery and re.search(r'glb|gltf',query): routes.append('blender-export-validation')
    godot=godot_routes(query)
    routes.extend(godot)
    # Pure Godot gameplay/evidence work must not pick up Blender domain owners from
    # words such as "controller" or "ramp".
    if godot and 'godot-asset-integration' not in godot and not re.search(r'blender|блендер|glb|gltf',query):
        return list(dict.fromkeys(routes))
    if re.search(r'зариг|риг\s+для\b|\brig\s+it\b|weight|skinning|rebind|rigging|вес[аоы]?\b|привяз|скиннинг|(?:create|repair|edit|fix|build) (?:the |an? )?(?:rig|armature|skeleton)|(?:созда|исправ|поправ|постро)\w*\s+(?:(?:нов\w*|эт\w*|текущ\w*)\s+)*(?:rig\b|риг\w*|арматур\w*|скелет\w*)',query): routes.append('blender-rigging-skinning')
    if (not godot or re.search(r"blender|блендер|анимиру|\banimate\b", query)) and re.search(r'(?:add|create|edit|fix|author|correct|bake).*\b(?:action|animation|clip|motion)|\banimate\b|анимиру|(?:добав|созда|исправ|запек).*анимац|loop|root motion|цикл',query): routes.append('blender-animation')
    recovery_redesign = re.search(
        r'\b(?:silhouette|proportions?|redesign|remodel|rebuild)\b|силуэт|пропорц|перестро|передел', query)
    new_recovery_geometry = re.search(
        r'\b(?:create|build|model|make)\s+(?:(?:a|an|the)\s+)?new\b|'
        r'(?:созда|смодел|постро|сдела)\w*\s+нов\w*', query)
    if recovery and not recovery_redesign and not new_recovery_geometry:
        return list(dict.fromkeys(routes))
    destruction = destruction_route(query)
    if destruction:
        routes.insert(0, 'blender-destruction-assets')
        # Existing source preparation is a stage. Co-load the form owner only
        # for actual new source construction or explicit primary-form revision.
        new_source = re.search(r'\b(?:create|build|model)\b|созда|смодел|постро', query)
        existing_source = re.search(r'\b(?:existing|unchanged|current)\b|существующ|готов\w*\s+(?:модел|ассет)', query)
        if not primary_geometry_revision(query) and (not new_source or existing_source):
            return list(dict.fromkeys(routes))
    if polishing and re.search(r'\b(?:sculpt|sculpting|sculpted|dyntopo|voxel\s+remesh|multires)\b|скульпт|ремеш|динтопо|мультирез', query):
        routes.append('blender-sculpting')
    # A stage-only request loads its existing procedure; asset nouns are context.
    # Explicit geometry creation may co-route with a requested UV/retopo stage.
    primary_revision = primary_geometry_revision(query)
    if (procedures or polishing or transfer) and not destruction and not primary_revision and not diorama_creation(query) and not re.search(
        r'\b(?:create|build|model|remodel|redesign|rework)\s+(?!(?:(?:an?|the)\s+)?(?:retopo|uv|material|texture|normal\s+map|bake|glow|emission|dirt|weathering|surface\s+crack|decal|logo|graphic|pattern|reference\s+surface\s+transfer))|'
        r'(?:созда|сдела|смодел|постро|передел|переработ)\w*\s+(?!(?:ретополог|uv|материал|текстур|разв[её]ртк|свечени|гряз|пот[её]ртост|декал|логотип|перенос))',query):
        return list(dict.fromkeys(routes))
    geometry = _geometry_terms(query)
    if re.search(r'гараж|\bgarages?\b|\b(?:building|buildings|house|houses|architecture|architectural|facade|façade|roof|modular\s+(?:building|architecture|kit|wall)|wall\s+module|floor\s+module|building\s+blockout)\b|здани|\bдом(?:ик\w*|а|у|ом|е)?\b|постройк|архитект|фасад|крыш(?:а|и|у|ей|е)\b|модульн.*(?:здани|дом|стен)',geometry): routes.append('blender-architecture-environment')
    if re.search(r'\b(?:environment\s+assets?|street\s+furniture|site\s+fixtures?|bench(?:es)?|street\s*lamps?|lamp\s*posts?|bollards?|hydrants?|litter\s*bins?|trash\s*bins?|bike\s*racks?|planters?|fence\s+panels?|railing\s+panels?|(?:traffic|roadside)\s+barriers?|road\s+signs?|street\s+signs?|standalone\s+signs?)\b|скамейк|скамь|\bзабор\w*|уличн.*фонар|фонарн.*столб|урн(?:а|ы|у|ой)?\b|боллард|гидрант|велопарков|заборн.*секц|секц.*забор|огражд.*секц',query): routes.append('blender-environment-assets')
    if re.search(r'\b(?:road|roads|street\s+surface|sidewalks?|pavements?|curbs?|kerbs?|gutters?|medians?|crosswalks?|pedestrian\s+crossing|paths?|trails?|road\s+shoulders?|intersections?|roundabouts?|ramps?|roadways?|lane\s+network)\b|дорог|тротуар|бордюр|поребрик|обочин|пешеходн.*переход|переход.*дорог|перекр[её]ст|тропин|дорожк|медиан|разделительн.*полос|съезд|рамп',geometry): routes.append('blender-roads-infrastructure')
    creating = diorama_creation(query) or bool(re.search(
        r"(?:\b(?:create|make|build|recreate|reconstruct)|(?:^|[.;\n]|\bthen\b)\s*model)\s+(?!(?:a |the )?(?:rig|animation|material|texture|export|render)\b)|"
        r"\b(?:созда|смодел|воссозда|постро|сдела)\w*\s+(?!(?:риг|анимац|материал|текстур|экспорт|рендер))", query))
    if creating and re.search(r"\b(?:лейк(?:а|у|е|и|ой|ою|ами)|леек|горш(?:ок|к(?:а|и|ов|ом|у|е))|watering cans?|flower ?pots?)\b", query):
        routes.append('blender-props')
    if creating and re.search(r"\b(?:растени(?:е|я|й|ю|ем|ями)|рост(?:ок|к(?:а|и|ов|ом|у|е))|seedlings?|sprouts?|plant)\b", query):
        routes.append('blender-vegetation')
    if re.search(r'\bбоч(?:к|ек)|\bbarrels?\b|\b(?:prop|props|furniture|(?:dining\s+|office\s+)?chairs?|stools?|tables?|shel(?:f|ves)|shelving|cabinets?|crates?|toolbox(?:es)?|tool\s+prop|wrench|hammer|bottle|book|clutter|decor|hand[- ]?held\s+(?:object|prop)|interior\s+prop|set[- ]?dressing\s+prop)\b|реквизит|мебел|стул|табурет|стол(?:ик|а|у|ом)?\b|полк(?:а|и|у|ой)?\b|шкаф|ящик|инструмент|молоток|гаечн.*ключ|бутылк|книг|декор|интерьерн.*проп|ручн.*предмет|мелк.*проп',query): routes.append('blender-props')
    vehicle_creation = geometry_intent(query) and not re.search(r"\blods?\b", query) and re.search(
        r'\b(?:машин(?!ист)|танк|бронетехник|броневик|багги|вездеход|гусеничн|седан|трактор)|'
        r'\b(?:tanks?|buggy|buggies|armou?red|tracked|sedans?|tractors?)\b', query)
    if vehicle_creation or re.search(r'\b(?:car|cars|vehicle|vehicles|truck|trucks|van|vans|bus|buses|motorcycles?|motorbikes?|scooters?|trailers?|bicycles?|bikes?|carts?|wheelbase|wheel\s+arch|vehicle\s+wheel|vehicle\s+tire|vehicle\s+tyre)\b|автомоб|грузовик|фургон|автобус|мотоцикл|скутер|прицеп|кол[её]сн.*(?:техник|транспорт|машин)',query): routes.append('blender-vehicle-modeling')
    if re.search(r'\b(?:consumer\s+electronics?|electronic\s+device|appliance|microwave|kettle|coffee\s+machine|vacuum\s+cleaner|computer|desktop\s+pc|monitor|television|\btv\b|game\s+console|console\s+device|router|keyboard|gamepad|controller|radio\s+device|speaker\s+device|camera\s+device|digital\s+device|product\s+device)\b|бытов.*техник|электрон.*устройств|цифров.*техник|компьютер|монитор|телевизор|приставк|микроволнов|чайник|кофемашин|пылесос|роутер|клавиатур|геймпад|контроллер|радиопри[её]м|колонк.*(?:аудио|электрон)',query): routes.append('blender-product-electronics-modeling')
    if re.search(r'\bradios?\b',query) and re.search(r'\b(?:ports?|controls?|enclosure|connectors?|vents?)\b',query):
        routes.append('blender-product-electronics-modeling')
    if re.search(r'\b(?:vegetation|foliage|tree|trees|sapling|saplings|shrub|shrubs|bush|bushes|grass|grasses|flower|flowers|vine|vines|reed|reeds|leaf\s+cluster|foliage\s+cluster|grass\s+patch|plants|potted\s+plant|plant\s+(?:asset|model|cluster|family))\b|растительн|дерев(?:о|ья|ьев|ьями)|сажен|куст|трав(?:а|ы|у|ой)|цвет(?:ок|ы|ов|ами)|листв|лоз(?:а|ы|у|ой)|камыш|тростник',query): routes.append('blender-vegetation')
    if re.search(r'\b(?:sculpt|sculpting|sculpted|dyntopo|dynamic\s+topology|voxel\s+remesh|multires(?:olution)?|face\s+sets?|sculpt\s+mask|clay\s+brush|crease\s+brush)\b|скульпт|скульптинг|динтопо|динамич.*тополог|воксельн.*ремеш|мультирез|мультирес',query): routes.append('blender-sculpting')
    animal_geometry = primary_geometry_revision(query) or re.search(
        r"\b(?:create|build|make|model|remodel|rebuild|redesign)\b|созда|смодел|сдела|передел|исправ\w* форм", query)
    animal = animal_geometry and not re.search(r"\b(?:rig|animation|material|uv)\s+for\b|(?:риг|материал)\w* для", query) and re.search(
        r"\b(?:животн|звер[ьяеи]|кот(?:а|у|ом|ы|ов|ёнок|енка)?\b|кош(?:к[аиуеой]+|ек)\b|собак|п[её]с\b|лис(?:а|у|иц|ы|ой)|"
        r"волк|медвед|птиц|кон[ьяю]\b|лошад|ящер|дракон|существ(?:о|а|у|ом)\b|четвероног)|"
        r"\b(?:quadrupeds?|animals?|creatures?|cats?|dogs?|fox(?:es)?|wol(?:f|ves)|bears?|birds?|horses?|"
        r"dragons?|anthropomorphic|furry|pets?)\b", query)
    if animal:
        routes.append("blender-animal-anthropomorphic-modeling")
    anime = anime_modeling_route(query)
    if anime: routes.append("blender-anime-character-modeling")
    robot = robot_modeling_route(query) or (geometry_intent(query) and re.search(
        r"брон\w* для робот|armou?r for (?:a |the )?robot", query))
    if robot: routes.append('blender-robot-mechanism-modeling')
    weapon = weapon_module_route(query)
    if weapon: routes.append('blender-weapon-module')
    character_creation = re.search(r'\b(?:create|build|make|model|remodel)\s+'
                                   r'(?:(?:an?|the|new|full-body|stylized|male|female|human|game|3d|realistic|low-poly|blue|red)\s+)*'
                                   r'(?:character|humanoid|fighter|person|avatar)\b|'
                                   r'(?:созда|сдела|смодел|передел)\w*\s+'
                                   r'(?:(?:модель|3d|[а-яё]+(?:ого|ую|ый|ий|ой|ые|ое|ных|ный|кого))\s+)*'
                                   r'(?:персонаж|гуманоид|боец|аватар)', query)
    if not animal and not anime and not robot and not weapon and (character_creation or human_form_creation(query) or re.search(r'(?:character|humanoid|fighter|person|персонаж|гуманоид|боец).*?(?:blockout|remodel|proportion|silhouette|geometry|mesh|блокаут|пропорц|силуэт|геометр|меш)|(?:blockout|remodel|proportion|silhouette|блокаут|пропорц|силуэт).*?(?:character|humanoid|fighter|person|персонаж|гуманоид|боец)',query)): routes.append('blender-character-modeling')
    if not routes:
        if re.search(r'review|diagnos|deform|looks wrong|проверь|деформац',query): return ['verification']
        return ['blender-pipeline'] if re.search(r'blender|asset|mesh|task|блендер|ассет|меш|задач', query) else []
    return list(dict.fromkeys(routes))


def human_form_creation(query):
    """Bind a creation verb to human geometry, not to a camera beside a human."""
    return bool(re.search(
        r'\b(?:create|build|make|model|sculpt|remodel)\s+'
        r'(?:(?:a|an|the|new|3d|human|realistic|stylized|male|female|model|of|this|that)\s+)*'
        r'(?:bust|head|face|person|man|woman)\b(?!\s+(?:texture|material|image|decal|mask)\b)|'
        r'(?:созда|сдела|смодел|вылеп|слепи)\w*\s+'
        r'(?:(?:3d|3д|модель|модели|этого|этой|[а-яё]+(?:ого|ую|ый|ий|ой|ое))\s+)*'
        r'(?:бюст|голов|лиц|человек|парн|мужчин|женщин|девушк)\w*', query))


def stage_phases(task, root):
    """Only explicit long stage chains, never infer a production state machine."""
    parts = re.split(r'(?:,\s*)?\b(?:then|затем|потом)\b|→', task, flags=re.I)
    if not 3 <= len(parts) <= 8: return []
    phases = [route_task(part.strip(), root=root) for part in parts]
    delivery = {'blender-rigging-skinning', 'blender-animation', 'blender-export-validation', 'godot-asset-integration'}
    if any(not p for p in phases) or len(delivery & {o for p in phases for o in p}) < 2: return []
    return phases


def route_task(task, *, root=ROOT):
    """PASS 0 precedes visual/text design; actual artifacts determine input mode."""
    explicit = resolve_identifier(root, task)
    if explicit: return [explicit]
    if re.fullmatch(r'(?:blender-|godot-|production-)[a-z-]+', task.strip().lower()):
        return []
    phases = stage_phases(task, root)
    if phases: return list(dict.fromkeys(o for phase in phases for o in phase))
    query = action_query(task)
    if re.fullmatch(r'(?:tools[_ -]?c\s+)?agent\s+vision',query):return ['verification']
    if re.search(r"\b(?:project profile|профиль проекта)\b.*(?:contract|checker|контракт)", query):
        return ["contracts-lint", "project-audit"]
    if re.search(r"(?:tools[_ -]?c|checker|валидатор).*(?:contract rule|l1 rule|правил\w* контракт)", query):
        return ["contracts-lint"]
    if re.search(r"(?:сравн\w*|compare)\b.*(?:референс|reference|before and after)|"
                 r"check whether.*(?:runtime|regress)|claim.*(?:looks|plays).*correctly", query):
        return ["verification"]
    if (re.search(r'\btools[_ -]?c\b',query) and re.search(r'review|audit|ревью|аудит|обзор',query)
            or re.search(r"состояни\w* проект|audit .*project|connect .*repository to tools[_ -]?c", query)):
        return ['project-audit']
    visual = bool(re.search(r'\b(?:images?|references?|blueprints?|photos?|multiview|multi-view)\b|'
                            r'референс|изображени|картинк|черт[её]ж|фото', query))
    if diorama_creation(query) and re.search(r"\.(?:png|webp|jpe?g)\b", query):
        visual = True
    visual = visual or (human_form_creation(query) and bool(re.search(
        r'\b(?:this|that)\s+(?:person|man|woman|head|face)|этого\s+(?:человек|парн|мужчин)|этой\s+(?:женщин|девушк)', query)))
    analysis = bool(re.search(r'\b(?:analy[sz]e|reconstruct|technical\s+reference\s+pack|pass\s*0)\b|'
                              r'проанализ|разбер\w*\s+референс|восстанов\w*\s+вид|пакет\s+референс', query))
    if visual and analysis and not geometry_intent(query) and not surface_transfer_route(query):
        return ['visual-reference-reconstruction']
    owners = _route_task(task)
    if any(o.startswith("godot-") for o in owners) and re.search(
            r"\b(?:looks wrong|is accepted|visual acceptance)\b", query):
        owners.append("verification")
    if assembly_fit_route(query):
        # Diagnosis leads; a requested repair keeps its domain owner beside it.
        rest = [o for o in owners if o not in ('verification', 'blender-assembly-fit')]
        owners = (['blender-assembly-fit', 'verification'] if not rest
                  else [*rest, 'blender-assembly-fit', *(['verification'] if 'verification' in owners else [])])
    if visual and analysis and owners in ([], ['blender-pipeline']):
        return ['visual-reference-reconstruction']
    module = "blender-weapon-module"
    host = next((name for name in ("blender-robot-mechanism-modeling", "blender-vehicle-modeling")
                 if name in owners), None)
    if module in owners:
        module_only = re.search(r"\bfor (?:the |a )?(?:car|vehicle|robot|mech)\b|для (?:машин|робот|танк)", query)
        leaders = [host, module] if host and not module_only else [module]
    else:
        leaders = [host] if host == "blender-robot-mechanism-modeling" else []
    owners = leaders + [o for o in owners if o not in leaders]
    domain = any(o.endswith('modeling') or o in {
        'blender-props', 'blender-architecture-environment', 'blender-environment-assets',
        'blender-roads-infrastructure', 'blender-vegetation', 'blender-sculpting',
        'blender-weapon-module'} for o in owners)
    description = bool(re.search(r'\b(?:description|text[ -]only|text[ -]brief|design\s+brief|without\s+(?:images?|references?))\b|'
                                  r'описани|текстов\w*\s+(?:бриф|задани)|без\s+референс', query))
    planning = bool(re.search(r'\b(?:canonical\s+concept|hero\s+view|concept\s+candidates|visual\s+concept)\b|'
                              r'визуальн\w*\s+концепт|выбер\w*\s+концепт', query))
    new_design = bool(re.search(r'\b(?:create|build|make|model)\b|(?:созда|сдела|смодел|постро)\w*', query))
    # A new breakable source still needs design analysis; preparation of an
    # approved/existing assembly remains a stage without restarting PASS0.
    destruction_design = 'blender-destruction-assets' in owners and new_design and not re.search(
        r'\b(?:existing|unchanged|current)\b|существующ|готов\w*\s+(?:модел|ассет)', query)
    if (description and analysis or planning) and owners in ([], ['blender-pipeline']):
        return ['visual-reference-reconstruction']
    stage_only = bool(procedure_routes(query)) and not domain
    # Generic creation can be a trivial primitive. Domain agents assess complexity
    # from actual inputs; explicit briefs and new articulated robot design need PASS 0.
    complex_design = new_design and 'blender-robot-mechanism-modeling' in owners
    if not stage_only and (visual or description or complex_design) and (geometry_intent(query) or human_form_creation(query)) and (domain or destruction_design or (visual or description) and owners == ['blender-pipeline']):
        owners = ['visual-reference-reconstruction', *owners]
    if diorama_creation(query) and "blender-export-validation" in owners:
        owners = [o for o in owners if o != "blender-export-validation"] + ["blender-export-validation"]
    return list(dict.fromkeys(owners))


_ANIME = 'skills/blender-anime-character-modeling/references/profile-'
# Anime skill profiles: deliver the regions a task touches; list the rest as conditional.
ANIME_PROFILES = {
    'body': (_ANIME + 'body.md',
             r'\b(?:body|proportions?|chibi|blockout|torso|limbs?|arms?|legs?|hands?|feet|neck|'
             r'shoulders?|outfit|cloth(?:es|ing)?|costume|dress|skirt|jacket|accessor\w*)\b|'
             r'тел[оаеу]|пропорц|чиби|блокаут|\bрук|\bног|\bше[яию]\b|плеч|одежд|костюм|плать|юбк|куртк|аксессуар',
             'Read before body/proportion/outfit work'),
    'face': (_ANIME + 'face.md',
             r'\b(?:face|facial|eyes?|eyelids?|lids?|lash(?:es)?|mouth|lips?|nose|expressions?|blink)\b|'
             r'лиц|глаз|\bвек|ресниц|\bрот\b|\bрта\b|губ|\bнос|мимик|выражени',
             'Read before face/eye/mouth construction'),
    'hair': (_ANIME + 'hair.md',
             r'\b(?:hair\w*|fringe|bangs|ponytails?|twintails?|braids?)\b|волос|прич[её]ск|ч[её]лк|хвостик|кос(?:а|ы|у|ичк)',
             'Read before hair construction'),
    'look': (_ANIME + 'look.md',
             r'\b(?:toon|outlines?|shading|shadows?|dark\s+patch|renders?|rendering|bloom|appearance)\b|'
             r'тун|контур|обводк|\bтен[иья]|шейдинг|рендер|пятн',
             'Read before shading diagnosis or appearance acceptance'),
}


def anime_profiles(query, limit=2):
    """Profiles for the regions a task names; a bare/new character starts with body.

    At most `limit` are delivered (in body → face → hair → look order); the rest
    stay conditional so the 60k context budget holds for whole-character tasks.
    """
    chosen = [key for key, (_, pattern, _) in ANIME_PROFILES.items() if re.search(pattern, query)]
    return set(chosen[:limit]) or {'body'}


def _context_documents(content):
    """Compatibility with cached two-argument readers; never reread their old body."""
    blocks = re.split(r'\n\n(?=SOURCE: [^\n]+\n\n)', content)
    result = []
    for block in blocks:
        marker, body = block.split('\n\n', 1)
        if not marker.startswith('SOURCE: '):
            raise ValueError('Canonical context has no document identity')
        result.append((marker[8:], body))
    return result


def _delivery_plan(owners, phases):
    # Explicit stage chains retain the original first-phase boundary. Do
    # not infer a production sequence for rigging, gameplay or recovery.
    design = 'visual-reference-reconstruction'
    export = 'blender-export-validation'
    if (phases or len(owners) < 2 or owners[0] != design or
            any(o.startswith('godot-') or o in ('blender-animation', 'blender-rigging-skinning',
                                                'blender-imported-asset-recovery') for o in owners)):
        return {'context': phases[0] if phases else owners}
    groups = {'design': [design], 'model': [o for o in owners if o not in (design, export)],
              'export': [export] if export in owners else []}
    return {k: v for k, v in groups.items() if v}


def _preview(root, task, owners, phases, reasons, plan):
    # Discovery has no bodies, SHA receipts, task echo or "read" claims.
    from skill_catalog import route_cards, search
    cards = []
    candidates = []
    if owners:
        records = route_cards(root, owners)
        for owner in owners:
            row = records[owner]
            cards.append(dict(id=owner, canonical=row['name'], reason=reasons[owner],
                              description=row['description'][:240]))
    else:
        matches = search(root, task, 3, metadata_only=True)
        candidates = [dict(id=r['name'], description=r['description'][:240])
                      for r in matches.get('results', [])]
    return dict(ok=bool(owners), status_scope='ROUTE_PREVIEW', context_loaded=False,
                execution_status='NOT_EVALUATED', acceptance_status='NOT_EVALUATED',
                routing=dict(owners=owners, sequence=phases, plan=plan if owners else {}),
                cards=cards, candidates=candidates, mode_order=list(plan) if owners else [],
                next_mode=next(iter(plan)) if owners else None,
                limits=('Suggestions only. Load the indicated mode with the same task before work. '
                        'Proceed only after actual upstream checks.' if owners else
                        'Clarify the operation or select a supported owner. No procedure loaded.'))


def context(root, task, max_chars=60000, known_documents=None, requested_documents=(), *, mode="context"):
    """Stateless atomic delivery. Receipts apply only to this caller's retained context.

    Clear receipts for a new agent/chat or after context loss. Missing documents
    are never cut mid-rule. Retained hashes must match current normalized UTF-8 text.
    """
    if mode not in ('context', 'preview', 'design', 'model', 'export'):
        raise ValueError('Unknown context mode')
    if mode == 'preview' and (known_documents or requested_documents):
        raise ValueError('Preview cannot consume receipts or request documents')
    requested=route_task(task, root=root)
    if not requested and mode == 'preview':
        return _preview(root, task, [], [], {}, {})
    if not requested:
        from skill_catalog import search
        matches = search(root, task, max_results=3).get("results", [])
        candidates = [dict(name=r["name"], reason=r["description"], matched_in=r["matched_in"]) for r in matches]
        question = ("Какой результат нужен и к какому объекту применить изменения?"
                    if re.search("[а-яё]", task.lower()) else "Which object and outcome should the task target?")
        return dict(ok=False, task=task, candidates=candidates, clarify=question, skills=[], documents=[], missing_documents=[],
                    conditional_documents=[], receipts={}, skill_usage=[],
                    routing=dict(owners=[], procedures=[], limits='No supported task intent; clarify the operation'),
                    error='No supported task intent; no procedure loaded')
    all_requested = requested
    phases = stage_phases(task, root)
    plan = _delivery_plan(all_requested, phases)
    if mode not in ('preview', 'context'):
        if mode not in plan:
            raise ValueError('Mode is not offered for this route. Request preview first.')
        requested = plan[mode]
    elif phases:
        requested = phases[0]
    deferred = [o for o in all_requested if o not in requested]
    explicit = resolve_identifier(root, task)
    query = action_query(task)
    reasons = {}
    for owner in all_requested:
        if explicit:
            reasons[owner] = 'explicit_identifier'
        elif phases:
            reasons[owner] = 'requested_stage_' + str(next(i for i, phase in enumerate(phases, 1) if owner in phase))
        elif re.search(r'(?<![\w-])' + re.escape(owner) + r'(?![\w-])', query):
            reasons[owner] = 'named_in_request'
        elif owner == 'blender-export-validation':
            reasons[owner] = ('export_or_roundtrip' if re.search(r'export|round.trip|экспорт', query)
                              else 'glb_or_gltf_delivery')
        elif owner == 'verification' and artistic_review_route(query):
            reasons[owner] = 'artistic_review'
        elif owner == 'blender-pipeline' and procedure_routes(query):
            reasons[owner] = 'pipeline_procedure'
        elif owner == 'visual-reference-reconstruction':
            reasons[owner] = 'reference_or_design_review'
        elif owner == 'verification' and 'blender-assembly-fit' in requested:
            reasons[owner] = 'assembly_fit_check'
        else:
            reasons[owner] = ('geometry_intent:' if geometry_intent(query) and
                              owner.startswith('blender-') else 'intent_rule:') + owner
    if mode == 'preview':
        return _preview(root, task, all_requested, phases, reasons, plan)
    procedures=procedure_routes(action_query(task)) if 'blender-pipeline' in requested else []
    known_documents = known_documents or {}
    if not isinstance(known_documents, dict) or any(not isinstance(p,str) or not isinstance(h,str)
            or not re.fullmatch(r'[0-9a-f]{64}',h) for p,h in known_documents.items()):
        raise ValueError('known_documents must map canonical paths to SHA-256 receipts')
    remaining=max(1,min(int(max_chars),200000))
    loaded=[]; documents={}; owner_documents=[]; conditional={}
    query = action_query(task)
    godot_only = (any(o.startswith("godot-") for o in requested)
                  and all(o == "verification" or o.startswith("godot-") for o in requested)
                  and not re.search(r"blender|блендер|\bgl[bt]f?\b|\.blend|модел|меш|\b(?:model|mesh)\b", query))
    manifest = catalog(root)
    reader = runpy.run_path(str(Path(__file__).with_name('read_blender_skill.py')))
    for name in requested:
        paths = reader['_paths_from_manifest'](manifest, name, task=query)
        content = _render_paths(root, paths, procedures if name == 'blender-pipeline' else ())
        blocks=_context_documents(content)
        # This pointer repeats foundation/pipeline rather than adding rules.
        defer={'skills/blender-pipeline/references/core.md':'Legacy compatibility pointer; foundation and pipeline are delivered directly'}
        if len(requested) > 1 or name == 'blender-robot-mechanism-modeling':
            # Multi-domain/large robot entry: acquire the full capture recipe when actually
            # capturing; retain the bounded renderer/fallback contract now.
            defer['docs/blender-evidence.md']='Read the full acquisition recipe before capture/snapshot/export'
            if len(requested) > 2:
                defer['skills/blender-pipeline/references/techniques/form-development.md']='Read before macro/form construction; domain entrypoints and design locks remain delivered'
        if godot_only:
            blocks = [(p, b) for p, b in blocks if not p.startswith(("docs/blender-evidence", "skills/blender-pipeline/"))]
            defer[DUAL_REVIEW] = "Read for a separate artistic review"
        if name == 'blender-anime-character-modeling':
            chosen = anime_profiles(action_query(task))
            for key, (path, _, reason) in ANIME_PROFILES.items():
                if key not in chosen: defer[path] = reason
        for p,b in blocks:
            if p in defer: conditional[p]=dict(path=p,sha256=hashlib.sha256(b.encode()).hexdigest(),reason=defer[p])
        blocks=[(p,b) for p,b in blocks if p not in defer]
        if not godot_only and (len(requested) > 1 or name == 'blender-robot-mechanism-modeling'):
            blocks.insert(1,('docs/blender-evidence-entry.md',existing(root,'docs/blender-evidence-entry.md').read_text(encoding='utf-8')))
        owner_documents.append((name,content,blocks))
    # Reserve entry gates before long recipes consume the transport budget. This
    # also protects the general character owner needed by the anime specialist.
    priority = []
    for _, _, blocks in owner_documents:
        priority.extend((p,b) for p,b in blocks if p == 'docs/foundation.md' or p.endswith('/SKILL.md') or p == CHARACTER_GATES)
    if 'visual-reference-reconstruction' in requested and set(requested) & CHARACTER_OWNERS:
        path = 'skills/blender-reference-surface-transfer/SKILL.md'
        body = existing(root,path).read_text(encoding='utf-8')
        conditional[path] = dict(path=path,sha256=hashlib.sha256(body.encode()).hexdigest(),
                                 reason='Read and acquire its workflow/record before executing the selected face transfer method')
    owner_documents[0][2][:0] = priority
    if requested_documents:
        if not isinstance(requested_documents,(list,tuple)):
            raise ValueError('requested_documents must be canonical Markdown paths')
        for path in requested_documents:
            if not isinstance(path,str) or not path.startswith(('docs/','skills/')) or not path.endswith('.md') or '..' in Path(path).parts:
                raise ValueError('Only canonical docs/skills Markdown can be requested')
            owner_documents[0][2].append((path,existing(root,path).read_text(encoding='utf-8')))
    missing=[]
    for name,full,blocks in owner_documents:
        parts=[]; absent=[]
        for path,body in blocks:
            digest=hashlib.sha256(body.encode()).hexdigest()
            if path in documents and documents[path]['sha256'] != digest:
                raise ValueError('Document changed during context assembly: '+path)
            if path not in documents:
                state='retained' if known_documents.get(path)==digest else 'pending'
                documents[path]=dict(path=path,sha256=digest,characters=len(body),status=state)
            row=documents[path]
            if row['status'] in ('retained','delivered'):
                continue
            block='SOURCE: '+path+'\n\n'+body
            required=len(block)+(2 if parts else 0)
            if required <= remaining:
                parts.append(block); remaining-=required; row['status']='delivered'
            else:
                absent.append(path)
                if path not in missing: missing.append(path)
        emitted='\n\n'.join(parts)
        loaded.append(dict(name=name,ok=not absent,canonical_root=str(root),content=emitted,
                           truncated=bool(absent),missing_documents=absent,
                           document_paths=list(dict.fromkeys(p for p,_ in blocks)),
                           sha256=hashlib.sha256(emitted.encode()).hexdigest(),
                           full_context_sha256=hashlib.sha256(full.encode()).hexdigest()))
    # Shared documents skipped by an earlier budget can be delivered later only
    # once. Acceptance follows the final document states for every owner.
    for row in loaded:
        row['missing_documents']=[p for p in row['document_paths'] if documents[p]['status']=='pending']
        row['ok']=not row['missing_documents']; row['truncated']=not row['ok']
    missing=[p for p in missing if documents[p]['status']=='pending']
    return dict(ok=all(s['ok'] for s in loaded),task=task,skills=loaded,
                mode=mode, status_scope='CONTEXT_DELIVERY', execution_status='NOT_EVALUATED',
                acceptance_status='NOT_EVALUATED',
                documents=list(documents.values()),missing_documents=missing,
                conditional_documents=list(conditional.values()),
                receipts={p:r['sha256'] for p,r in documents.items() if r['status']!='pending'},
                receipt_scope='Caller-retained context only; reset after compaction/context loss or a new agent/chat',
                delivery='Shared documents emitted once; SOURCE blocks remain whole. Read conditional references before their operation.',
                routing=dict(owners=all_requested,active_owners=requested,deferred_owners=deferred,
                             reasons=reasons,
                             sequence=phases,procedures=procedures,
                             limits='ok covers active context only. Load each deferred owner after actual upstream evidence; these suggestions do not execute stages'),
                skill_usage=[dict(id=name,status='DISCOVERED',reason='Routed context delivery is not proof of reading or execution',
                                  execution=[],verification=[]) for name in all_requested],
                workflow_requirements=([dict(receipt='QA schema 3',stages=['FACE','DETAIL','FINAL'],
                                              checker='tools/qa_gate.py',contract=CHARACTER_GATES)]
                                       if set(requested) & CHARACTER_OWNERS else []),
                verification_mode='ARTISTIC_REVIEW' if artistic_review_route(task) else 'STANDARD',
                review_requirements=([dict(receipt='Existing QA receipt + dual_verification v1',
                                          critic='QA judge reviews evidence. Optional independent read-only agent without edit history, otherwise SELF_REVIEW',
                                          checker='tools/qa_gate.py',contract=DUAL_REVIEW)]
                                     if artistic_review_route(task) else []),
                error=None if not missing else 'Required documents omitted by budget; request missing_documents with retained receipts or increase max_chars')


def fingerprints(root):
    manifest=catalog(root)
    contexts={alias:hashlib.sha256(render(root,alias).encode()).hexdigest() for alias in manifest['blender_aliases']}
    def sha(path):
        return hashlib.sha256(existing(root, path).read_bytes()).hexdigest()

    paths = {file.relative_to(root).as_posix()
             for pattern in ("skills/**/*.md", "docs/*.md", "skills/*/scripts/**/*")
             for file in Path(root).glob(pattern)
             if file.is_file() and "__pycache__" not in file.parts and file.suffix != ".pyc"}
    routers = ("tools/mcp_runtime.py", "tools/read_blender_skill.py", "tools/skill_catalog.py")
    full = dict(manifest_sha256=sha("manifest.json"), router_sha256={p: sha(p) for p in routers},
                documents={p: sha(p) for p in sorted(paths)})
    digest = hashlib.sha256(json.dumps(full, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(**full, catalog_digest=digest, architecture=manifest['version'],canonical_root=str(root),contexts=contexts,
                context_digest=hashlib.sha256(json.dumps(contexts,sort_keys=True).encode()).hexdigest())
