"""Metadata-only tracing for the Charity Lens agent (Episode 9 rules), shared by the notebook run and the app.

A span keeps names, page numbers, scores, lengths, token counts and timings. The root span keeps the
question and the agent's final answer (the scorers read the citations in it), never report text.
"""
import types

import mlflow
from mlflow.entities import SpanType


def instrument(agent):
    'Wrap the tools and the model client of the agent module in place; return a traced answer().'
    raw_search, raw_uc, raw_genie, raw_answer = agent.search_reports, agent.call_uc, agent.ask_genie, agent.answer

    def search_reports(question, file_name=None):
        with mlflow.start_span(name='search_reports', span_type=SpanType.RETRIEVER) as span:
            span.set_inputs({'question': question, 'file_name': file_name})
            result = raw_search(question, file_name)
            span.set_outputs([{'file_name': h['file_name'], 'page_number': h['page_number'],
                               'score': round(float(h['score']), 3), 'text_chars': len(h['text'])} for h in result])
        return result

    def call_uc(name, **args):
        with mlflow.start_span(name='call_uc', span_type=SpanType.TOOL) as span:
            span.set_inputs({'name': name, **args})
            result = raw_uc(name, **args)
            span.set_outputs({'characters': len(str(result))})
        return result

    def ask_genie(question):
        with mlflow.start_span(name='ask_genie', span_type=SpanType.TOOL) as span:
            span.set_inputs({'question': question})
            result = raw_genie(question)
            span.set_outputs({'characters': len(str(result))})
        return result

    agent.search_reports, agent.call_uc, agent.ask_genie = search_reports, call_uc, ask_genie

    real_client = agent.w.serving_endpoints.get_open_ai_client

    def traced_client():
        real_create = real_client().chat.completions.create

        def create(**kwargs):
            with mlflow.start_span(name='llm_call', span_type=SpanType.CHAT_MODEL) as span:
                span.set_inputs({'model': kwargs.get('model'), 'messages': len(kwargs.get('messages') or [])})
                resp = real_create(**kwargs)
                usage = getattr(resp, 'usage', None)
                span.set_outputs({'tool_calls': [tc.function.name for c in (resp.choices or [])
                                                 for tc in (c.message.tool_calls or [])],
                                  'input_tokens': usage.prompt_tokens if usage else None,
                                  'output_tokens': usage.completion_tokens if usage else None})
                return resp
        return types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))

    agent.w.serving_endpoints.get_open_ai_client = traced_client

    def answer(question, question_id=None, source='notebook'):
        with mlflow.start_span(name='charity_lens_question', span_type=SpanType.AGENT) as span:
            mlflow.update_current_trace(tags={k: v for k, v in {'question_id': question_id, 'source': source}.items() if v})
            span.set_inputs({'question': question})
            result = raw_answer(question)
            span.set_outputs(result['answer'])
        return result

    return answer
