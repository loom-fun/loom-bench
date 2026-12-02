import { appendFileSync } from 'node:fs';
export default function(pi: any) {
  pi.on('before_provider_request', async (event: any) => {
    const p = event.payload;
    if (!p || p.model !== 'Inkling-2-Mini') return;
    const input: any = {};
    for (const key of ['model','messages','tools','reasoning_effort','chat_template_kwargs','enable_thinking']) {
      if (p[key] !== undefined) input[key] = p[key];
    }
    const response = await fetch('http://127.0.0.1:8160/v1/chat/completions/input_tokens', {
      method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(input)
    });
    if (!response.ok) throw new Error(`Input token count failed: ${response.status} ${await response.text()}`);
    const counted: any = await response.json();
    const remaining = 200000 - counted.input_tokens;
    if (remaining < 1) throw new Error('The 200,000-token context is full.');
    const payload = {...p, max_tokens: remaining};
    delete payload.max_completion_tokens;
    for (const key of ['temperature','top_p','top_k','min_p','seed','repeat_penalty','repetition_penalty','presence_penalty','frequency_penalty','typical_p','logit_bias']) delete payload[key];
    appendFileSync(process.env.PI_CODING_AGENT_DIR + '/../sampling-audit.jsonl', JSON.stringify({time: new Date().toISOString(), sampling_mode:'repository-default', transmitted_sampler_keys: Object.keys(payload).filter(k => ['temperature','top_p','top_k','min_p','seed'].includes(k))}) + '\n');
    appendFileSync(process.env.PI_CODING_AGENT_DIR + '/../provider-requests.jsonl', JSON.stringify(payload) + '\n');
    appendFileSync(process.env.PI_CODING_AGENT_DIR + '/../request-limits.jsonl', JSON.stringify({
      time: new Date().toISOString(), input_tokens: counted.input_tokens, max_tokens: remaining,
      context_limit: 200000, reasoning_effort: p.reasoning_effort
    }) + '\n');
    return payload;
  });
}
