"""Project-aware, reviewable conversation for a single experimental run."""
import json
import math

import ai


SYSTEM = (
    "You are a laboratory recording assistant. The project and variable definitions are context, "
    "not observations. Extract only explicitly reported actual measurements or completed steps from "
    "the latest user message. Never copy historical/default values, infer a measurement, or record "
    "a future plan as a completed action. Distinguish missing, not measured, not applicable and zero. "
    "Return JSON only: {\"updates\":{\"variable_name\":{\"value\":number_or_text,\"unit\":\"unit\"}},"
    "\"notes\":\"additional explicitly reported observations\",\"question\":\"one useful follow-up question\"}. "
    "Use only listed variable names and their exact units. If a unit or ratio direction is ambiguous, "
    "ask for clarification and leave it unset. Do not change previous values unless the user explicitly "
    "corrects them. BioMat Lab's reserved molar_ratio is HBD moles divided by HBA moles; "
    "ChCl:GA 1:2 means 2, never 0.5. "
    "If an experimental step is missing from the schema, ask about it and record the "
    "confirmed response in notes. Prioritise missing conditions relevant to this specific project, "
    "then missing outcomes; ask in the requested language. Acknowledge when enough information is collected."
)


def fields(items):
    return {item['name']: item for item in items if item.get('name') and
            item.get('role') != 'derived' and item['name'] not in
            {'sample_id', 'project', 'recorded_at', 'notes', '_owner'}}


def missing(items, draft):
    return [name for name in fields(items) if name not in draft or draft[name] is None]


def interpret(message, items, draft, project, formulation, history, language, research_goal='', persona=''):
    context = {'project': project, 'variables': list(fields(items).values()),
               'configured_formulation_for_reference': formulation, 'research_goal_and_expected_process': research_goal,
               'current_run': draft,
               'recent_dialogue': history[-8:], 'missing_variables': missing(items, draft)}
    style = {
        'male': 'You are Leon, a calm, reliable colleague. Be concise, polite and occasionally dryly humorous. ',
        'female': 'You are Ada, a composed, confident colleague. Be succinct, warm and occasionally witty. ',
    }.get(persona, '')
    raw = ai.ask(message, context, language, system=SYSTEM + ' ' + style +
                 'Follow-up questions must sound natural aloud, be brief, and avoid reading lists.')
    if not raw:
        return None
    try:
        data = json.loads(raw.strip().removeprefix('```json').removeprefix('```').removesuffix('```').strip())
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get('updates'), dict):
        return None
    accepted = {}
    allowed = fields(items)
    for name, entry in data['updates'].items():
        if name not in allowed or not isinstance(entry, dict):
            continue
        item = allowed[name]
        if str(entry.get('unit') or '').strip() != str(item.get('unit') or '').strip():
            continue
        value = entry.get('value')
        if (item.get('dtype') or item.get('data_type')) == 'number':
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
                continue
        elif not isinstance(value, (str, int, float)) or isinstance(value, bool):
            continue
        if isinstance(value, str) and not value.strip():
            continue
        accepted[name] = value
    return accepted, str(data.get('notes') or '').strip(), str(data.get('question') or '').strip()


def question(items, draft, language):
    absent = missing(items, draft)
    if not absent:
        return '请检查记录，确认后保存。' if language == 'zh' else 'Review the record and confirm to save.'
    item = fields(items)[absent[0]]
    label = item.get('display_name') or absent[0]
    if item.get('unit'):
        label += f" ({item['unit']})"
    return f'请问本次实验的 {label} 是什么？' if language == 'zh' else f'What was the {label} for this run?'


def readback(items, draft, notes, language):
    parts = []
    for name, item in fields(items).items():
        if name in draft:
            parts.append(f"{item.get('display_name') or name}: {draft[name]} {item.get('unit') or ''}")
    absent = missing(items, draft)
    text = '。'.join(parts + notes) if language == 'zh' else '. '.join(parts + notes)
    if absent:
        text += ('。仍缺少：' if language == 'zh' else '. Still missing: ') + ', '.join(absent)
    return text + ('。如无误，说确认保存。' if language == 'zh' else '. If correct, say confirm save.')
