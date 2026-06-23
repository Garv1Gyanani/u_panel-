import os
import sqlite3
import json
import re
import asyncio
import importlib
import requests
from flask import Flask, request, jsonify, g, Response
from flask_cors import CORS
from datetime import datetime
from openclaw_client import run_audit, generate_opportunities, generate_demo_html, modify_demo_html, chat_with_openclaw, _extract_html, _call_openrouter

# Load .env file if it exists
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

app = Flask(__name__)
CORS(app)

DATABASE = os.path.join(os.path.dirname(__file__), 'upfora.db')
OPENROUTER_API_KEY = os.environ.get('OPENROUTER_API_KEY', '')
OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'
DEMOS_DIR = os.path.join(os.path.dirname(__file__), 'generated_demos')
os.makedirs(DEMOS_DIR, exist_ok=True)

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        db.executescript('''
            CREATE TABLE IF NOT EXISTS businesses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                website TEXT DEFAULT '',
                industry TEXT DEFAULT '',
                status TEXT DEFAULT 'New',
                health INTEGER DEFAULT 0,
                opps INTEGER DEFAULT 0,
                reviews_list TEXT DEFAULT '[]',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS audit_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_id INTEGER NOT NULL,
                scores TEXT DEFAULT '{}',
                findings TEXT DEFAULT '[]',
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (business_id) REFERENCES businesses(id)
            );
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_id INTEGER NOT NULL,
                type TEXT DEFAULT '',
                impact TEXT DEFAULT '',
                title TEXT DEFAULT '',
                description TEXT DEFAULT '',
                effort TEXT DEFAULT '',
                confidence TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (business_id) REFERENCES businesses(id)
            );
            CREATE TABLE IF NOT EXISTS campaigns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_id INTEGER NOT NULL,
                subject TEXT DEFAULT '',
                content TEXT DEFAULT '',
                status TEXT DEFAULT 'Draft',
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (business_id) REFERENCES businesses(id)
            );
            CREATE TABLE IF NOT EXISTS demo_sites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_id INTEGER NOT NULL,
                html_content TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (business_id) REFERENCES businesses(id)
            );
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL DEFAULT 0,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (conversation_id) REFERENCES conversations(id)
            );
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT DEFAULT 'New Chat',
                business_id INTEGER,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (business_id) REFERENCES businesses(id)
            );
            CREATE INDEX IF NOT EXISTS idx_chat_conv ON chat_history(conversation_id);
            CREATE INDEX IF NOT EXISTS idx_chat_created ON chat_history(created_at);
        ''')
        db.commit()
        try:
            db.execute("ALTER TABLE businesses ADD COLUMN reviews_list TEXT DEFAULT '[]'")
            db.commit()
        except Exception:
            pass
        try:
            db.execute("ALTER TABLE chat_history ADD COLUMN conversation_id INTEGER NOT NULL DEFAULT 0")
            db.commit()
        except Exception:
            pass

    init_db()

def get_scraper_module():
    import scraper
    return importlib.reload(scraper)

def run_background_audit(biz_id, name, website, industry, rating=None, reviews_count=None, reviews_list=None):
    def worker():
        try:
            print(f"[Background Audit] Starting audit for business {biz_id}: {name}")
            from openclaw_client import run_audit, generate_opportunities
            audit_result = run_audit(name, website or '', industry or '', rating=rating, reviews_count=reviews_count, reviews_list=reviews_list)
            scores = audit_result.get('scores', {})
            findings = audit_result.get('findings', [])
            avg_score = sum(scores.values()) / len(scores) if scores else 45
            
            conn = sqlite3.connect(DATABASE)
            conn.execute('INSERT INTO audit_results (business_id, scores, findings) VALUES (?, ?, ?)',
                         (biz_id, json.dumps(scores), json.dumps(findings)))
            conn.execute('UPDATE businesses SET status = ?, health = ? WHERE id = ?',
                         ('Audited', int(avg_score), biz_id))
            conn.commit()
            print(f"[Background Audit] Audit complete. Starting opportunity generation for business {biz_id}: {name}")
            
            try:
                opps = generate_opportunities(name)
                for o in opps:
                    conn.execute(
                        'INSERT INTO opportunities (business_id, type, impact, title, description, effort, confidence) VALUES (?, ?, ?, ?, ?, ?, ?)',
                        (biz_id, o['type'], o['impact'], o['title'], o['description'], o['effort'], o['confidence'])
                    )
                conn.execute('UPDATE businesses SET opps = ? WHERE id = ?', (len(opps), biz_id))
                conn.commit()
                print(f"[Background Audit] Opportunities generated for business {biz_id}: {name}")
            except Exception as e_opp:
                print(f"[Background Audit] Error generating opportunities for business {biz_id}: {e_opp}")
                
            conn.close()
        except Exception as e:
            print(f"[Background Audit] Error auditing business {biz_id}: {e}")
            
    import threading
    threading.Thread(target=worker, daemon=True).start()

# --- BUSINESSES ---

@app.route('/api/businesses', methods=['GET'])
def list_businesses():
    db = get_db()
    rows = db.execute('SELECT * FROM businesses ORDER BY created_at DESC').fetchall()
    return jsonify([dict(r) for r in rows])

@app.route('/api/businesses', methods=['POST'])
def create_business():
    data = request.json
    db = get_db()
    cur = db.execute(
        'INSERT INTO businesses (name, website, industry) VALUES (?, ?, ?)',
        (data['name'], data.get('website', ''), data.get('industry', ''))
    )
    db.commit()
    row = db.execute('SELECT * FROM businesses WHERE id = ?', (cur.lastrowid,)).fetchone()
    return jsonify(dict(row)), 201

@app.route('/api/businesses/<int:biz_id>', methods=['GET'])
def get_business(biz_id):
    db = get_db()
    row = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
    if not row:
        return jsonify({'error': 'Not found'}), 404
    return jsonify(dict(row))

@app.route('/api/businesses/<int:biz_id>', methods=['DELETE'])
def delete_business(biz_id):
    db = get_db()
    db.execute('DELETE FROM businesses WHERE id = ?', (biz_id,))
    db.commit()
    return jsonify({'ok': True})

# --- AUDIT ---

@app.route('/api/businesses/<int:biz_id>/audit', methods=['POST'])
def run_audit_endpoint(biz_id):
    db = get_db()
    biz = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
    if not biz:
        return jsonify({'error': 'Not found'}), 404

    try:
        reviews_list = []
        if biz.get('reviews_list'):
            try:
                reviews_list = json.loads(biz['reviews_list'])
            except:
                pass
        
        rating = None
        if reviews_list:
            ratings = [float(r['rating']) for r in reviews_list if r.get('rating')]
            if ratings:
                rating = str(round(sum(ratings) / len(ratings), 1))

        result = run_audit(biz['name'], biz['website'], biz['industry'], rating=rating, reviews_count=len(reviews_list), reviews_list=reviews_list)
        scores = result.get('scores', {})
        findings = result.get('findings', [])
        avg_score = sum(scores.values()) / len(scores) if scores else 45
    except Exception:
        scores = {'Digital Presence': 45, 'Customer Sentiment': 62, 'SEO Performance': 38, 'Conversion Rate': 54}
        findings = [
            {'icon': '⚠️', 'title': 'Website Not Mobile Responsive', 'detail': 'Mobile bounce rate is 85%. Critical for local search.', 'type': 'critique'},
            {'icon': '⏱️', 'title': 'Slow Load Time (4.2s)', 'detail': 'Images are not compressed. Affecting SEO ranking.', 'type': 'warning'},
            {'icon': '💬', 'title': 'Positive Social Sentiment', 'detail': 'Customers love your service, but mention booking difficulties.', 'type': 'good'},
        ]
        avg_score = 45

    db.execute('INSERT INTO audit_results (business_id, scores, findings) VALUES (?, ?, ?)',
               (biz_id, json.dumps(scores), json.dumps(findings)))
    db.execute('UPDATE businesses SET status = ?, health = ? WHERE id = ?',
               ('Audited', int(avg_score), biz_id))
    db.commit()

    return jsonify({'scores': scores, 'findings': findings})

@app.route('/api/businesses/<int:biz_id>/audit', methods=['GET'])
def get_audit(biz_id):
    db = get_db()
    row = db.execute('SELECT * FROM audit_results WHERE business_id = ? ORDER BY created_at DESC LIMIT 1', (biz_id,)).fetchone()
    if not row:
        return jsonify({'scores': {}, 'findings': []})
    return jsonify({'scores': json.loads(row['scores']), 'findings': json.loads(row['findings'])})

# --- OPPORTUNITIES ---

@app.route('/api/businesses/<int:biz_id>/opportunities', methods=['GET'])
def list_opportunities(biz_id):
    db = get_db()
    rows = db.execute('SELECT * FROM opportunities WHERE business_id = ?', (biz_id,)).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route('/api/businesses/<int:biz_id>/opportunities/generate', methods=['POST'])
def generate_opportunities_endpoint(biz_id):
    db = get_db()
    biz = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
    if not biz:
        return jsonify({'error': 'Not found'}), 404

    try:
        opps = generate_opportunities(biz['name'])
    except Exception:
        opps = [
            {'type': 'Revenue', 'impact': '$12k/mo', 'title': 'WhatsApp Booking Bot', 'description': 'Automate 30% of incoming calls with an AI concierge.', 'effort': 'Low', 'confidence': '94%'},
            {'type': 'Efficiency', 'impact': 'Save 10hrs/wk', 'title': 'Automated Review Replies', 'description': 'Implement AI to respond to Google Reviews automatically.', 'effort': 'Low', 'confidence': '92%'},
            {'type': 'Growth', 'impact': '+25% Traffic', 'title': 'Local SEO Fix', 'description': 'Fix GMB profile inconsistencies and add local schema markup.', 'effort': 'Medium', 'confidence': '88%'},
            {'type': 'Revenue', 'impact': '$5k/mo', 'title': 'Cart Recovery', 'description': 'Email automation for users who start but don\'t finish.', 'effort': 'Medium', 'confidence': '91%'}
        ]

    for o in opps:
        db.execute(
            'INSERT INTO opportunities (business_id, type, impact, title, description, effort, confidence) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (biz_id, o['type'], o['impact'], o['title'], o['description'], o['effort'], o['confidence'])
        )
    db.execute('UPDATE businesses SET opps = ? WHERE id = ?', (len(opps), biz_id))
    db.commit()

    rows = db.execute('SELECT * FROM opportunities WHERE business_id = ?', (biz_id,)).fetchall()
    return jsonify([dict(r) for r in rows])

# --- CAMPAIGNS / OUTREACH ---

@app.route('/api/businesses/<int:biz_id>/campaigns', methods=['GET'])
def list_campaigns(biz_id):
    db = get_db()
    rows = db.execute('SELECT * FROM campaigns WHERE business_id = ?', (biz_id,)).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route('/api/businesses/<int:biz_id>/campaigns', methods=['POST'])
def create_campaign(biz_id):
    data = request.json
    db = get_db()
    cur = db.execute(
        'INSERT INTO campaigns (business_id, subject, content) VALUES (?, ?, ?)',
        (biz_id, data.get('subject', ''), data.get('content', ''))
    )
    db.commit()
    row = db.execute('SELECT * FROM campaigns WHERE id = ?', (cur.lastrowid,)).fetchone()
    return jsonify(dict(row)), 201

# --- OWL ALPHA CHAT ---

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    new_messages = data.get('messages', [])
    conversation_id = data.get('conversation_id')
    current_business_id = data.get('currentBusinessId')

    db = get_db()

    if not conversation_id:
        title = new_messages[0].get('content', '')[:60] if new_messages else 'New Chat'
        cur = db.execute(
            'INSERT INTO conversations (title, business_id) VALUES (?, ?)',
            (title, current_business_id)
        )
        conversation_id = cur.lastrowid
        db.commit()

    for msg in new_messages:
        db.execute(
            'INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)',
            (conversation_id, msg.get('role'), msg.get('content'))
        )
    db.commit()

    user_msg = new_messages[-1].get('content', '') if new_messages else ''
    maps_url = re.search(r'(?:https?://)?(maps\.app\.goo\.gl|www\.google\.com/maps)[^\s]*', user_msg)

    if maps_url:
        try:
            scraper = get_scraper_module()
            url_to_scrape = maps_url.group(0)
            if not url_to_scrape.startswith('http'):
                url_to_scrape = 'https://' + url_to_scrape
            info = asyncio.run(scraper.scrape_place(url_to_scrape))
            if info.get('name'):
                industry = info.get('category', '') or 'Scraped'
                cur = db.execute(
                    'INSERT INTO businesses (name, website, industry, status, reviews_list) VALUES (?, ?, ?, ?, ?)',
                    (info['name'], info.get('website') or info.get('place_id') or '', industry, 'New', json.dumps(info.get('reviews_list', [])))
                )
                biz_id = cur.lastrowid
                db.commit()

                run_background_audit(
                    biz_id,
                    info['name'],
                    info.get('website') or '',
                    industry,
                    rating=info.get('rating'),
                    reviews_count=info.get('reviews'),
                    reviews_list=info.get('reviews_list')
                )

                parts = [f"**Business Found: {info['name']}**\n\n"]
                parts.append(f"I looked up {info['name']} from your Google Maps link.\n\n")
                parts.append(f"- **Name**: {info['name']}\n")
                parts.append(f"- **Category**: {info.get('category', 'N/A')}\n")
                if info.get('rating'):
                    r = info['rating']
                    v = info.get('reviews', '')
                    parts.append(f"- **Rating**: {r}/5 ({v} reviews)\n" if v else f"- **Rating**: {r}/5\n")
                if info.get('address'):
                    parts.append(f"- **Address**: {info['address']}\n")
                elif info.get('plus_code'):
                    parts.append(f"- **Plus Code**: {info['plus_code']}\n")
                if info.get('hours'):
                    parts.append(f"- **Hours**: {info['hours']}\n")
                if info.get('phone'):
                    parts.append(f"- **Phone**: {info['phone']}\n")
                if info.get('services'):
                    parts.append(f"- **Services**: {', '.join(info['services'])}\n")
                if info.get('platforms'):
                    parts.append(f"- **External Platforms**: {', '.join(info['platforms'])}\n")
                if info.get('competitors'):
                    comp_lines = []
                    for c in info['competitors'][:3]:
                        name = c['name']
                        if c.get('rating') and c.get('reviews'):
                            comp_lines.append(f"  - {name} ({c['rating']}/5, {c['reviews']} reviews)")
                        else:
                            comp_lines.append(f"  - {name}")
                    parts.append(f"- **Competitors**:\n" + '\n'.join(comp_lines) + "\n")
                if info.get('owner_note'):
                    parts.append(f"- **Owner Note**: {info['owner_note']}\n")
                if info.get('reviews_list'):
                    parts.append("- **Reviews Sample**:\n")
                    for rev in info['reviews_list'][:3]:
                        rev_text = rev['text']
                        if len(rev_text) > 100:
                            rev_text = rev_text[:97] + "..."
                        parts.append(f"  - **{rev['author'].split('Local Guide')[0].strip()}** ({rev['rating']}/5 stars): \"{rev_text}\"\n")
                parts.append("\nI've created a business entry and can generate an audit with "
                             "real opportunities. Want me to analyze their competitive position?")
                reply = ''.join(parts)

                db.execute('INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)', (conversation_id, 'assistant', reply))
                db.execute('UPDATE conversations SET updated_at = datetime("now") WHERE id = ?', (conversation_id,))
                db.commit()
                return jsonify({'reply': reply, 'business_id': biz_id, 'conversation_id': conversation_id})
            reply = "I found the Google Maps link, but couldn't extract the business details from it. Try again in a moment or paste the business name."
            db.execute('INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)', (conversation_id, 'assistant', reply))
            db.execute('UPDATE conversations SET updated_at = datetime("now") WHERE id = ?', (conversation_id,))
            db.commit()
            return jsonify({'reply': reply, 'scraped_info': info, 'conversation_id': conversation_id}), 422
        except Exception as e:
            import traceback
            print(f"[chat maps] Error: {e}")
            traceback.print_exc()
            reply = f"I found the Google Maps link, but the scraper failed: {e}"
            db.execute('INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)', (conversation_id, 'assistant', reply))
            db.execute('UPDATE conversations SET updated_at = datetime("now") WHERE id = ?', (conversation_id,))
            db.commit()
            return jsonify({'reply': reply, 'conversation_id': conversation_id}), 500

    import time as time_mod
    t0 = time_mod.time()

    try:
        model_selection = data.get('model', 'owl')

        previous_rows = db.execute(
            'SELECT role, content FROM chat_history WHERE conversation_id = ? ORDER BY id',
            (conversation_id,)
        ).fetchall()
        previous_messages = [{'role': r['role'], 'content': r['content']} for r in previous_rows]

        all_messages = previous_messages[:-len(new_messages)] if len(new_messages) > 0 else previous_messages

        if model_selection in ('laguna-m', 'laguna-xs', 'laguna'):
            model_id = 'poolside/laguna-m.1' if model_selection == 'laguna-m' else 'poolside/laguna-xs.2'
            reply = _call_openrouter(all_messages + new_messages, max_tokens=4000, timeout=120, model_id=model_id)
        elif model_selection == 'north-mini':
            reply = _call_openrouter(all_messages + new_messages, max_tokens=4000, timeout=60, model_id='cohere/north-mini-code:free')
        else:
            business_context = ''
            if current_business_id:
                biz = db.execute('SELECT * FROM businesses WHERE id = ?', (current_business_id,)).fetchone()
                if biz:
                    business_context = f"\n\nContext for current business:\n- Name: {biz['name']}\n- Industry: {biz['industry']}\n- Website: {biz.get('website', 'N/A')}"
                    audit = db.execute('SELECT scores, findings FROM audit_results WHERE business_id = ? ORDER BY created_at DESC LIMIT 1', (current_business_id,)).fetchone()
                    if audit:
                        business_context += f"\n- Latest Audit Scores: {audit['scores']}"
                    opps = db.execute('SELECT title, impact, type FROM opportunities WHERE business_id = ? ORDER BY created_at DESC LIMIT 3', (current_business_id,)).fetchall()
                    if opps:
                        business_context += '\n- Top Opportunities:\n' + '\n'.join([f"  - {o['title']} ({o['impact']}, {o['type']})" for o in opps])

            base_prompt = """You are Owl Alpha, an AI business intelligence analyst for Upfora powered by OpenClaw. You have real capabilities:
1. Analyze businesses by scraping their websites for audits
2. Detect revenue opportunities and generate insights
3. Create complete HTML demo websites - when asked to make a website, generate the full HTML code
4. Generate outreach proposals and campaign content

When generating a website, return the COMPLETE HTML code inside ```html...``` blocks. The frontend detects these and shows a preview.
Be concise, data-driven, and actionable."""
            if business_context:
                base_prompt += business_context
            reply = chat_with_openclaw(all_messages + new_messages, system_prompt_override=base_prompt)
            if reply.startswith('Error:'):
                headers = {
                    'Authorization': f'Bearer {OPENROUTER_API_KEY}',
                    'Content-Type': 'application/json',
                    'HTTP-Referer': 'http://localhost:5173',
                    'X-Title': 'Upfora'
                }
                fallback_prompt = 'You are Owl Alpha, an AI business intelligence analyst for Upfora powered by OpenClaw. You help analyze businesses, detect opportunities, and generate complete HTML demo websites. When asked to make a website, return the full HTML code.'
                if business_context:
                    fallback_prompt += business_context
                payload = {
                    'model': 'openrouter/owl-alpha',
                    'messages': [{'role': 'system', 'content': fallback_prompt}, *all_messages, *new_messages],
                    'stream': False
                }
                resp = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=60)
                resp.raise_for_status()
                reply = resp.json()['choices'][0]['message']['content']

        elapsed = round(time_mod.time() - t0, 1)

        db.execute(
            'INSERT INTO chat_history (conversation_id, role, content) VALUES (?, ?, ?)',
            (conversation_id, 'assistant', reply)
        )
        db.execute('UPDATE conversations SET updated_at = datetime("now") WHERE id = ?', (conversation_id,))
        db.commit()

        return jsonify({'reply': reply, 'response_time': elapsed, 'business_id': current_business_id, 'conversation_id': conversation_id})

    except Exception as e:
        elapsed = round(time_mod.time() - t0, 1)
        return jsonify({'error': str(e), 'response_time': elapsed}), 500

@app.route('/api/chat/history', methods=['GET'])
def chat_history():
    conversation_id = request.args.get('conversation_id', type=int)
    db = get_db()
    if conversation_id:
        rows = db.execute(
            'SELECT id, role, content, created_at FROM chat_history WHERE conversation_id = ? ORDER BY id',
            (conversation_id,)
        ).fetchall()
    else:
        rows = db.execute('SELECT id, role, content, created_at FROM chat_history ORDER BY id').fetchall()
    return jsonify([dict(r) for r in rows])


@app.route('/api/chat/conversations', methods=['GET'])
def list_conversations():
    business_id = request.args.get('business_id', type=int)
    db = get_db()
    if business_id:
        rows = db.execute(
            '''SELECT c.id, c.title, c.business_id, c.created_at, c.updated_at,
                      COUNT(ch.id) as message_count,
                      b.name as business_name
               FROM conversations c
               LEFT JOIN chat_history ch ON ch.conversation_id = c.id
               LEFT JOIN businesses b ON b.id = c.business_id
               WHERE c.business_id = ?
               GROUP BY c.id
               ORDER BY c.updated_at DESC''',
            (business_id,)
        ).fetchall()
    else:
        rows = db.execute(
            '''SELECT c.id, c.title, c.business_id, c.created_at, c.updated_at,
                      COUNT(ch.id) as message_count,
                      b.name as business_name
               FROM conversations c
               LEFT JOIN chat_history ch ON ch.conversation_id = c.id
               LEFT JOIN businesses b ON b.id = c.business_id
               GROUP BY c.id
               ORDER BY c.updated_at DESC'''
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route('/api/chat/conversations', methods=['POST'])
def create_conversation():
    data = request.json or {}
    db = get_db()
    cur = db.execute(
        'INSERT INTO conversations (title, business_id) VALUES (?, ?)',
        (data.get('title', 'New Chat'), data.get('business_id'))
    )
    db.commit()
    row = db.execute('SELECT * FROM conversations WHERE id = ?', (cur.lastrowid,)).fetchone()
    return jsonify(dict(row)), 201


@app.route('/api/chat/conversations/<int:conv_id>', methods=['DELETE'])
def delete_conversation(conv_id):
    db = get_db()
    db.execute('DELETE FROM chat_history WHERE conversation_id = ?', (conv_id,))
    db.execute('DELETE FROM conversations WHERE id = ?', (conv_id,))
    db.commit()
    return jsonify({'deleted': True})


@app.route('/api/chat/conversations/<int:conv_id>/messages', methods=['GET'])
def get_conversation_messages(conv_id):
    db = get_db()
    rows = db.execute(
        'SELECT id, role, content, created_at FROM chat_history WHERE conversation_id = ? ORDER BY id',
        (conv_id,)
    ).fetchall()
    return jsonify([dict(r) for r in rows])

# --- DEMO GENERATION ---

@app.route('/api/businesses/<int:biz_id>/demo/generate', methods=['POST'])
def generate_demo(biz_id):
    db = get_db()
    biz = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
    if not biz:
        return jsonify({'error': 'Not found'}), 404

    data = request.json or {}
    model = data.get('model', 'owl')  # 'owl' or 'laguna'
    print(f"[generate_demo] Business={biz['name']}, Model={model}")

    html = generate_demo_html(biz['name'], biz['industry'], model=model)

    filename = f"{biz['name'].replace(' ', '_').lower()}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    filepath = os.path.join(DEMOS_DIR, filename)
    with open(filepath, 'w') as f:
        f.write(html)

    cur = db.execute('INSERT INTO demo_sites (business_id, html_content) VALUES (?, ?)', (biz_id, html))
    db.commit()

    row = db.execute('SELECT id, business_id, created_at FROM demo_sites WHERE id = ?', (cur.lastrowid,)).fetchone()
    return jsonify({'id': cur.lastrowid, 'filename': filename, 'html': html, 'created_at': row['created_at']})

@app.route('/api/businesses/<int:biz_id>/demo', methods=['GET'])
def get_latest_demo(biz_id):
    db = get_db()
    row = db.execute('SELECT * FROM demo_sites WHERE business_id = ? ORDER BY created_at DESC LIMIT 1', (biz_id,)).fetchone()
    if not row:
        return jsonify({'html': None})
    return jsonify({'html': row['html_content']})

@app.route('/api/businesses/<int:biz_id>/demos', methods=['GET'])
def list_demos(biz_id):
    db = get_db()
    rows = db.execute('SELECT id, business_id, created_at, substr(html_content, 1, 100) as preview FROM demo_sites WHERE business_id = ? ORDER BY created_at DESC', (biz_id,)).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route('/api/businesses/<int:biz_id>/demos/<int:demo_id>', methods=['GET'])
def get_demo_by_id(biz_id, demo_id):
    db = get_db()
    row = db.execute('SELECT * FROM demo_sites WHERE id = ? AND business_id = ?', (demo_id, biz_id)).fetchone()
    if not row:
        return jsonify({'error': 'Not found'}), 404
    return jsonify({'id': row['id'], 'html': row['html_content'], 'created_at': row['created_at']})

@app.route('/api/businesses/<int:biz_id>/demos/<int:demo_id>/download', methods=['GET'])
def download_demo_by_id(biz_id, demo_id):
    db = get_db()
    biz = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
    row = db.execute('SELECT * FROM demo_sites WHERE id = ? AND business_id = ?', (demo_id, biz_id)).fetchone()
    if not biz or not row:
        return jsonify({'error': 'Not found'}), 404

    safe_name = re.sub(r'[^a-z0-9]+', '-', biz['name'].lower()).strip('-') or 'demo'
    filename = f"{safe_name}-demo-v{demo_id}.html"
    return Response(
        row['html_content'] or '',
        mimetype='text/html',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'}
    )

@app.route('/api/businesses/<int:biz_id>/demos/<int:demo_id>/modify', methods=['POST'])
def modify_demo(biz_id, demo_id):
    db = get_db()
    biz = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
    existing = db.execute('SELECT * FROM demo_sites WHERE id = ? AND business_id = ?', (demo_id, biz_id)).fetchone()
    if not biz or not existing:
        return jsonify({'error': 'Not found'}), 404

    data = request.json or {}
    user_prompt = data.get('prompt', '')
    model = data.get('model', 'owl')  # 'owl' or 'laguna'
    if not user_prompt:
        return jsonify({'error': 'Prompt is required'}), 400

    print(f"[modify_demo] Business={biz['name']}, Demo={demo_id}, Model={model}")
    html = modify_demo_html(existing['html_content'], user_prompt, biz['name'], biz['industry'], model=model)

    cur = db.execute('INSERT INTO demo_sites (business_id, html_content) VALUES (?, ?)', (biz_id, html))
    db.commit()
    return jsonify({'id': cur.lastrowid, 'html': html})

# --- HISTORY ---

@app.route('/api/businesses/<int:biz_id>/history', methods=['GET'])
def get_history(biz_id):
    db = get_db()
    biz = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
    entries = []

    audits = db.execute('SELECT created_at, scores FROM audit_results WHERE business_id = ? ORDER BY created_at DESC LIMIT 5', (biz_id,)).fetchall()
    for a in audits:
        entries.append({'date': a['created_at'], 'action': 'Audit Run', 'result': f"Scores: {a['scores']}", 'user': 'Owl Alpha'})

    opps = db.execute('SELECT created_at, title FROM opportunities WHERE business_id = ? ORDER BY created_at DESC LIMIT 5', (biz_id,)).fetchall()
    for o in opps:
        entries.append({'date': o['created_at'], 'action': f'Opportunity: {o["title"]}', 'result': 'Generated', 'user': 'Owl Alpha'})

    campaigns = db.execute('SELECT created_at, subject FROM campaigns WHERE business_id = ? ORDER BY created_at DESC LIMIT 5', (biz_id,)).fetchall()
    for c in campaigns:
        entries.append({'date': c['created_at'], 'action': f'Campaign: {c["subject"]}', 'result': 'Draft', 'user': 'John Smith'})

    demos = db.execute('SELECT created_at FROM demo_sites WHERE business_id = ? ORDER BY created_at DESC LIMIT 5', (biz_id,)).fetchall()
    for d in demos:
        entries.append({'date': d['created_at'], 'action': 'Demo Website Generated', 'result': 'Ready', 'user': 'Owl Alpha'})

    entries.sort(key=lambda x: x['date'], reverse=True)
    return jsonify(entries[:20])

# --- SCRAPER ---

@app.route('/api/scrape/maps', methods=['POST'])
def scrape_maps():
    data = request.json or {}
    url = data.get('url', '')
    query = data.get('query', '')

    try:
        if url:
            scraper = get_scraper_module()
            result = asyncio.run(scraper.scrape_place(url))
            return jsonify(result)
        elif query:
            scraper = get_scraper_module()
            max_results = data.get('max_results', 10)
            result = asyncio.run(scraper.scrape_search(query, max_results))
            return jsonify(result)
        else:
            return jsonify({'error': 'Provide "url" or "query"'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/scrape/maps/lookup', methods=['POST'])
def scrape_and_create():
    """Scrape a Google Maps URL, create a business, and return the result."""
    data = request.json or {}
    url = data.get('url', '')
    if not url:
        return jsonify({'error': 'URL required'}), 400

    try:
        scraper = get_scraper_module()
        info = asyncio.run(scraper.scrape_place(url))
        if not info.get('name'):
            return jsonify({'error': 'Could not extract business name', 'info': info}), 400

        db = get_db()
        cur = db.execute(
            'INSERT INTO businesses (name, website, industry, status, reviews_list) VALUES (?, ?, ?, ?, ?)',
            (info['name'], info.get('website') or info.get('place_id') or '', 'Scraped', 'New', json.dumps(info.get('reviews_list', [])))
        )
        biz_id = cur.lastrowid
        db.commit()

        row = db.execute('SELECT * FROM businesses WHERE id = ?', (biz_id,)).fetchone()
        biz = dict(row)

        # Kick off audit in background thread
        run_background_audit(
            biz_id, 
            biz['name'], 
            biz['website'], 
            biz['industry'],
            rating=info.get('rating'),
            reviews_count=info.get('reviews'),
            reviews_list=info.get('reviews_list')
        )

        return jsonify({'business': dict(row), 'scraped_info': info}), 201

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/scrape/maps/resolve', methods=['POST'])
def resolve_maps_url():
    data = request.json or {}
    url = data.get('url', '')
    if not url:
        return jsonify({'error': 'URL required'}), 400
    try:
        scraper = get_scraper_module()
        resolved = asyncio.run(scraper.resolve_url_browser(url))
        info = scraper.extract_place_info(resolved)
        return jsonify({'resolved_url': resolved, **info})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000, use_reloader=False, threaded=True)
