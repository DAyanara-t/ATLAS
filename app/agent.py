"""Bounded plan -> tool -> validation loop. Demo mode makes no LLM calls."""
import os
import json
from typing import TypedDict, Literal
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from app.quality import profile, candidates, validate, transform_rows

class Plan(BaseModel):
    actions: list[Literal['trim_text', 'normalize_date', 'normalize_decimal', 'normalize_codes', 'fill_missing_total']] = Field(max_length=5)
    reason: str = Field(max_length=500)

class State(TypedDict, total=False):
    rows: list[dict]
    before: dict
    after: dict
    plan: dict
    attempts: int
    changes: list[dict]
    trace: list[dict]
    findings: list[dict]
    mode: str

def planning(state):
    mode = os.getenv('AGENT_MODE', 'demo')
    available = candidates(state['rows'])
    summary = profile(state['rows'])
    if mode == 'gemini':
        if not os.getenv('GOOGLE_API_KEY') or not os.getenv('GEMINI_MODEL'):
            raise RuntimeError('Configure GOOGLE_API_KEY y GEMINI_MODEL en .env')
        from langchain_google_genai import ChatGoogleGenerativeAI
        llm = ChatGoogleGenerativeAI(model=os.environ['GEMINI_MODEL'], temperature=0, timeout=45, max_retries=1)
        # Only counts/actions go to the LLM, never CSV values or arbitrary SQL.
        plan = llm.with_structured_output(Plan).invoke([
            ('system', 'Eres el planificador de calidad. Selecciona herramientas de la lista available_actions. '
             'Orden recomendado: trim_text, normalize_codes, normalize_date, normalize_decimal, fill_missing_total. '
             'No inventes datos. Devuelve acciones únicas y una razón breve en español.'),
            ('human', json.dumps(summary))])
        if isinstance(plan, dict):
            plan = Plan.model_validate(plan)
    elif mode == 'demo':
        plan = Plan(actions=available, reason='Plan determinista de demostración según transformaciones aplicables.')
    else:
        raise ValueError('AGENT_MODE debe ser demo o gemini')
    actions = list(dict.fromkeys(a for a in plan.actions if a in available))
    return {'plan': {'actions': actions, 'reason': plan.reason}, 'mode': mode,
            'attempts': state.get('attempts', 0) + 1,
            'trace': state.get('trace', []) + [{'node': 'planner', 'mode': mode, 'actions': actions, 'reason': plan.reason}]}

def execute(state):
    rows, changes = state['rows'], list(state.get('changes', []))
    trace = list(state['trace'])
    for action in state['plan']['actions']:
        result = transform_rows.invoke({'rows': rows, 'action': action})
        rows = result['rows']
        changes.extend(result['changes'])
        trace.append({'node': 'tool', 'action': action, 'changed_cells': len(result['changes'])})
    return {'rows': rows, 'changes': changes, 'trace': trace}

def verify(state):
    after = profile(state['rows'])
    return {'after': after, 'findings': validate(state['rows']),
            'trace': state['trace'] + [{'node': 'validator', 'summary': after}]}

def route(state):
    return 'planner' if state['after']['available_actions'] and state['attempts'] < 3 else END

builder = StateGraph(State)
builder.add_node('planner', planning)
builder.add_node('tools', execute)
builder.add_node('validator', verify)
builder.add_edge(START, 'planner')
builder.add_edge('planner', 'tools')
builder.add_edge('tools', 'validator')
builder.add_conditional_edges('validator', route, {'planner': 'planner', END: END})
graph = builder.compile()

def run_quality(rows):
    return graph.invoke({'rows': rows, 'before': profile(rows), 'changes': [], 'trace': [], 'attempts': 0},
                        config={'recursion_limit': 15})
