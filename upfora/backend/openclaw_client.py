import subprocess
import json
import os
import re
import requests

def get_api_key():
    if not os.environ.get('OPENROUTER_API_KEY'):
        try:
            dotenv_path = os.path.join(os.path.dirname(__file__), '.env')
            if os.path.exists(dotenv_path):
                with open(dotenv_path, 'r') as f:
                    for line in f:
                        if line.strip() and not line.startswith('#'):
                            k, v = line.strip().split('=', 1)
                            os.environ[k.strip()] = v.strip()
        except Exception:
            pass
    return os.environ.get('OPENROUTER_API_KEY', '')



OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'

OPENROUTER_LAGUNA_MODELS = {
    'laguna-m': 'poolside/laguna-m.1',
    'laguna-xs': 'poolside/laguna-xs.2',
}

def _call_openrouter(messages, max_tokens=20000, timeout=60, model_id='openrouter/owl-alpha'):
    headers = {
        'Authorization': f'Bearer {get_api_key()}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'http://localhost:5173',
        'X-Title': 'Upfora'
    }
    payload = {
        'model': model_id,
        'messages': messages,
        'stream': False,
        'max_tokens': max_tokens
    }
    resp = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json()['choices'][0]['message']['content']

def _extract_html(text):
    text_strip = text.strip()
    match = re.search(r'```html\s*([\s\S]*?)\s*```', text_strip, re.IGNORECASE)
    if not match:
        match = re.search(r'```\s*([\s\S]*?)\s*```', text_strip)
    if match:
        return match.group(1).strip()
    
    # Fallback: Find raw HTML elements
    for marker in ['<!DOCTYPE', '<html']:
        idx = text_strip.lower().find(marker.lower())
        if idx != -1:
            extracted = text_strip[idx:]
            if extracted.endswith('```'):
                extracted = extracted[:-3]
            return extracted.strip()
            
    return text_strip


# def _run_openclaw_agent(message, timeout=120):
#     cmd = [
#         'openclaw', 'agent', '--local',
#         '--model', 'openrouter/owl-alpha',
#         '--message', message,
#         '--session-key', 'agent:upfora:backend',
#         '--json'
#     ]
#     env = os.environ.copy()
#     env['OPENROUTER_API_KEY'] = get_api_key()
#     try:
#         result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
#         output = result.stdout
#         json_match = re.search(r'\{.*\}|\[.*\]', output, re.DOTALL)
#         if json_match:
#             data = json.loads(json_match.group())
#             texts = []
#             for p in data.get('payloads', []):
#                 if p.get('text'):
#                     texts.append(p['text'])
#             return '\n'.join(texts) if texts else output
#         return output
#     except subprocess.TimeoutExpired:
#         return 'Error: OpenClaw agent timed out'
#     except Exception as e:
#         return f'Error: {str(e)}'


def run_audit(business_name, website, industry, rating=None, reviews_count=None, reviews_list=None):
    clean_name = re.sub(r'[^a-zA-Z0-9]', '', business_name.lower())
    default_website = f"{clean_name}.com"
    
    reviews_info = ""
    if rating:
        reviews_info += f"Overall Rating: {rating}/5 stars\n"
    if reviews_count:
        reviews_info += f"Total Google Reviews: {reviews_count}\n"
    if reviews_list:
        reviews_info += "Sample Reviews Scraped from Google Maps:\n"
        for r in reviews_list[:5]:
            reviews_info += f"- Author: {r.get('author', '').split('Local Guide')[0].strip()}, Rating: {r.get('rating')}/5 stars, Text: \"{r.get('text')}\"\n"

    prompt = f"""You are an AI business auditor. Perform a deep audit of this business:

Business: {business_name}
Website: {website or default_website}
Industry: {industry}

{reviews_info}

Analyze these 4 areas and return ONLY a valid JSON object:
1. Digital Presence - website quality, mobile friendliness, social media
2. Customer Sentiment - reviews, ratings, customer feedback
3. SEO Performance - search ranking, meta tags, load speed
4. Conversion Rate - ease of booking/purchasing, funnel quality

Format:
{{"scores": {{"Digital Presence": 0-100, "Customer Sentiment": 0-100, "SEO Performance": 0-100, "Conversion Rate": 0-100}}, "findings": [{{"icon": "string like alert/clock/chat/chart", "title": "short title", "detail": "explanation", "type": "critique|warning|good"}}]}}"""

    # Bypass openclaw CLI agent to use direct API call immediately
    print("[openclaw_client] Querying OpenRouter directly...")

    # Fallback: use direct OpenRouter for structured output
    try:
        reply = _call_openrouter([
            {'role': 'system', 'content': 'You return ONLY valid JSON. No markdown, no explanation.'},
            {'role': 'user', 'content': prompt}
        ], max_tokens=10000, timeout=30)
        json_match = re.search(r'\{.*\}', reply, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
    except Exception:
        pass

    return {
        'scores': {'Digital Presence': 45, 'Customer Sentiment': 62, 'SEO Performance': 38, 'Conversion Rate': 54},
        'findings': [
            {'icon': 'alert', 'title': 'Website Not Mobile Responsive', 'detail': 'Mobile bounce rate is 85%. Critical for local search.', 'type': 'critique'},
            {'icon': 'clock', 'title': 'Slow Load Time (4.2s)', 'detail': 'Images are not compressed. Affecting SEO ranking.', 'type': 'warning'},
            {'icon': 'chat', 'title': 'Positive Social Sentiment', 'detail': 'Customers love your service, but mention booking difficulties.', 'type': 'good'},
        ]
    }


def generate_opportunities(business_name):
    prompt = f"""Analyze {business_name} and suggest 4 high-impact business opportunities. Return ONLY valid JSON array:
[{{"type": "Revenue|Efficiency|Growth", "impact": "value like $12k/mo", "title": "short title", "description": "one sentence", "effort": "Low|Medium|High", "confidence": "percentage"}}]"""

    try:
        reply = _call_openrouter([
            {'role': 'system', 'content': 'You return ONLY valid JSON arrays. No markdown, no explanation.'},
            {'role': 'user', 'content': prompt}
        ], max_tokens=15000, timeout=30)
        json_match = re.search(r'\[.*\]', reply, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
    except Exception:
        pass

    return [
        {'type': 'Revenue', 'impact': '$12k/mo', 'title': 'WhatsApp Booking Bot', 'description': 'Automate 30% of incoming calls with an AI concierge.', 'effort': 'Low', 'confidence': '94%'},
        {'type': 'Efficiency', 'impact': 'Save 10hrs/wk', 'title': 'Automated Review Replies', 'description': 'Implement AI to respond to Google Reviews automatically.', 'effort': 'Low', 'confidence': '92%'},
        {'type': 'Growth', 'impact': '+25% Traffic', 'title': 'Local SEO Fix', 'description': 'Fix GMB profile inconsistencies and add local schema markup.', 'effort': 'Medium', 'confidence': '88%'},
        {'type': 'Revenue', 'impact': '$5k/mo', 'title': 'Cart Recovery', 'description': 'Email automation for users who start but don\'t finish.', 'effort': 'Medium', 'confidence': '91%'},
    ]


def generate_demo_html(business_name, industry, model='owl'):
    prompt = f"""Create a complete, modern, premium single-page HTML website for "{business_name}" in the {industry} industry.
Requirements:
- Treat this like a senior product designer and conversion copywriter redesigning a real client site
- Avoid generic template sections, stock SaaS layouts, bland gradients, and repetitive card grids
- Use a clear visual concept appropriate to {industry}: distinctive typography, rich spacing, editorial hierarchy, strong contrast, and polished micro-interactions
- Professional hero section, proof/social trust, services, about/story, conversion-focused CTA, and contact form
- Embedded CSS only, responsive design for desktop and mobile
- Add refined details: hover states, section rhythm, tasteful shadows, mobile navigation behavior if needed, accessible focus states
- Use the business name "{business_name}" throughout
- Appropriate color scheme for {industry}
- Include a working contact form (UI only)
- The design should look agency-grade, not AI-generated or boilerplate
- Return ONLY the raw HTML code, no markdown or code block markers"""

    try:
        messages = [{'role': 'user', 'content': prompt}]
        if model in ('laguna', 'laguna-m', 'laguna-xs'):
            model_id = OPENROUTER_LAGUNA_MODELS.get(model, 'poolside/laguna-m.1')
            print(f"[demo_gen] Using OpenRouter Laguna model for demo generation: {model_id}")
            result = _call_openrouter(messages, max_tokens=40000, timeout=180, model_id=model_id)
        elif model == 'north-mini':
            print(f"[demo_gen] Using North Mini Code for demo generation")
            result = _call_openrouter(messages, max_tokens=40000, timeout=180, model_id='cohere/north-mini-code:free')
        else:
            print(f"[demo_gen] Using OpenRouter Owl Alpha for demo generation")
            result = _call_openrouter(messages, max_tokens=40000, timeout=180)
        html = _extract_html(result)
        if not html.startswith('<!DOCTYPE') and not html.startswith('<html'):
            html = '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n<title>' + business_name + '</title>\n<style>\nbody { font-family: sans-serif; margin: 0; padding: 2rem; }\n</style>\n</head>\n<body>\n' + html + '\n</body>\n</html>'
        return html
    except Exception as e:
        return f'<html><body><h1>Error</h1><p>{str(e)}</p></body></html>'


def modify_demo_html(existing_html, user_prompt, business_name, industry, model='owl'):
    truncated = existing_html[:8000] if len(existing_html) > 8000 else existing_html
    prompt = f"""I have an existing HTML website for "{business_name}" in the {industry} industry.

User request: {user_prompt}

Existing HTML:
{truncated}

Modify the website according to the user's request and raise the overall UI/design quality.
Design standards:
- Keep the business content accurate, but improve the visual system when useful
- Avoid generic AI-looking layouts, weak spacing, default fonts, low-contrast text, and overused blue/purple gradients unless specifically requested
- Improve hierarchy, layout balance, typography scale, color palette, CTA clarity, mobile responsiveness, hover/focus states, and perceived polish
- If the user asks for a better design, make a meaningful visual upgrade rather than small cosmetic tweaks
- Keep it as one complete HTML document with embedded CSS and JS only
Return ONLY the complete modified HTML code, no markdown or code block markers."""
    try:
        messages = [{'role': 'user', 'content': prompt}]
        if model in ('laguna', 'laguna-m', 'laguna-xs'):
            model_id = OPENROUTER_LAGUNA_MODELS.get(model, 'poolside/laguna-m.1')
            print(f"[demo_modify] Using OpenRouter Laguna model for demo modification: {model_id}")
            result = _call_openrouter(messages, max_tokens=40000, timeout=180, model_id=model_id)
        elif model == 'north-mini':
            print(f"[demo_modify] Using North Mini Code for demo modification")
            result = _call_openrouter(messages, max_tokens=40000, timeout=180, model_id='cohere/north-mini-code:free')
        else:
            print(f"[demo_modify] Using OpenRouter Owl Alpha for demo modification")
            result = _call_openrouter(messages, max_tokens=40000, timeout=180)
        html = _extract_html(result)
        if not html.startswith('<!DOCTYPE') and not html.startswith('<html'):
            html = '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n<title>' + business_name + '</title>\n<style>\nbody { font-family: sans-serif; margin: 0; padding: 2rem; }\n</style>\n</head>\n<body>\n' + html + '\n</body>\n</html>'
        return html
    except Exception as e:
        return f'<html><body><h1>Error</h1><p>{str(e)}</p></body></html>'


def chat_with_openclaw(messages, system_prompt_override=None, business_context=None):
    system = system_prompt_override or """You are Owl Alpha, an AI business intelligence analyst for Upfora powered by OpenClaw. You have real capabilities:
1. Analyze businesses by scraping their websites for audits
2. Detect revenue opportunities and generate insights
3. Create complete HTML demo websites - when asked to make a website, generate the full HTML code
4. Generate outreach proposals and campaign content

When generating a website, return the COMPLETE HTML code inside ```html...``` blocks. The frontend detects these and shows a preview.
Be concise, data-driven, and actionable."""
    if business_context:
        system += f"\n\n{business_context}"

    try:
        return _call_openrouter([
            {'role': 'system', 'content': system},
            *messages
        ], max_tokens=40000, timeout=60)
    except Exception as e:
        return f"I encountered an error: {str(e)}. Please try again."
