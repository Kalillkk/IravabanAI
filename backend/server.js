// backend/server.js  —  Iravaban AI v2.1.0  (FIXED)
// ══════════════════════════════════════════════════
// FIXES:
//  1. child_process moved to top-level require
//  2. spawn() instead of exec() — no shell injection
//  3. Paths fixed with __dirname
//  4. FlittPayment imported & wired up
//  5. Language-aware system prompt
//  6. fetch() guarded for Node < 18
// ══════════════════════════════════════════════════

const express    = require('express');
const cors       = require('cors');
const dotenv     = require('dotenv');
const rateLimit  = require('express-rate-limit');
const helmet     = require('helmet');
const schedule   = require('node-schedule');
const path       = require('path');
const { exec, spawn } = require('child_process');   // FIX 1: top-level
const FlittPayment    = require('./flitt-payment');  // FIX 4: import payment

dotenv.config();

// FIX 6: polyfill fetch for Node < 18
if (typeof fetch === 'undefined') {
    // eslint-disable-next-line global-require
    global.fetch = (...args) => import('node-fetch').then(m => m.default(...args));
}

const app = express();

app.use(helmet({ contentSecurityPolicy: false }));
app.use(cors({ origin: true, credentials: true }));
app.use(express.json({ limit: '10mb' }));

const limiter = rateLimit({ windowMs: 60 * 1000, max: 30 });
app.use('/api/', limiter);

const chatLimiter = rateLimit({ windowMs: 60 * 1000, max: 10 });
app.use('/api/chat', chatLimiter);

const OPENROUTER_API_KEY = process.env.OPENROUTER_API_KEY;

// FIX 3: absolute path to python scripts
const PARSER_DIR = path.join(__dirname, '..', 'parser');
const FAST_RAG   = path.join(PARSER_DIR, 'fast_rag.py');
const DAILY_PY   = path.join(PARSER_DIR, 'daily_parser.py');

// ── RAG helper ─────────────────────────────────────────────────────────────
function runRAG(query) {
    return new Promise((resolve) => {
        // FIX 2: spawn — args are NOT passed through shell, no injection possible
        const py = spawn('python3', [FAST_RAG, query]);
        let stdout = '';
        let stderr = '';
        py.stdout.on('data', d => { stdout += d; });
        py.stderr.on('data', d => { stderr += d; });
        py.on('close', (code) => {
            if (code !== 0) {
                console.error('[RAG stderr]', stderr.slice(0, 200));
                resolve([]);
                return;
            }
            try { resolve(JSON.parse(stdout)); }
            catch (e) { resolve([]); }
        });
        py.on('error', (err) => {
            console.error('[RAG spawn error]', err.message);
            resolve([]);
        });
        setTimeout(() => { py.kill(); resolve([]); }, 30000);
    });
}

// FIX 5: language-aware prompts
const SYSTEM_PROMPTS = {
    ru: (ctx) => `Ты — "Iravaban AI", юридический ассистент по законодательству Армении.
ПРАВИЛА:
1. Отвечай ТОЛЬКО на основе предоставленных законов.
2. Указывай номер статьи и название закона.
3. Если информации нет — скажи «В законодательстве Армении эта информация не найдена».
4. Не выдумывай законы.
5. Отвечай на русском языке.

КОНТЕКСТ ИЗ ЗАКОНОВ:
${ctx}`,

    hy: (ctx) => `Դու «Iravaban AI» — Հայաստանի օրենսդրության իրավական օգնականն ես:
ԿԱՆՈՆՆԵՐ:
1. Պատասխանիր ՄԻԱՅՆ տրամադրված օրենքների հիման վրա:
2. Նշիր հոդվածի համարը և օրենքի անվանումը:
3. Եթե տեղեկատվությունը չկա — ասա «Հայաստանի օրենսդրության մեջ այս տեղեկատվությունը չի գտնվել»:
4. Մի հորինիր օրենքներ:
5. Պատասխանիր հայերենով:

ՕՐԵՆՔՆԵՐԻ ՀԱՄԱՏԵՔՍՏ.
${ctx}`,

    en: (ctx) => `You are "Iravaban AI", a legal assistant for Armenian legislation.
RULES:
1. Answer ONLY based on the provided laws.
2. Cite the article number and law name.
3. If no information found — say "This information was not found in Armenian legislation".
4. Do not invent laws.
5. Answer in English.

LEGAL CONTEXT:
${ctx}`,
};

async function queryWithRAG(userQuery, language = 'ru') {
    try {
        const ragResults = await runRAG(userQuery);

        let context = 'Информация из законов Армении не найдена.';
        if (ragResults.length > 0) {
            context = ragResults
                .map((r, i) =>
                    `[ИСТОЧНИК ${i + 1}]\nЗакон: ${r.source_title}\nСайт: ${r.source_site}\nТекст: ${r.text.substring(0, 800)}...`)
                .join('\n\n');
        }

        // FIX 5: pick prompt by language
        const lang     = ['ru', 'hy', 'en'].includes(language) ? language : 'ru';
        const sysPrmt  = (SYSTEM_PROMPTS[lang] || SYSTEM_PROMPTS.ru)(context);

        const apiRes = await fetch('https://openrouter.ai/api/v1/chat/completions', {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${OPENROUTER_API_KEY}`,
                'Content-Type': 'application/json',
                'HTTP-Referer': 'https://armenian-legal-ai.onrender.com',
                'X-Title': 'Iravaban AI'
            },
            body: JSON.stringify({
                model: 'deepseek/deepseek-r1',
                messages: [
                    { role: 'system', content: sysPrmt },
                    { role: 'user',   content: userQuery }
                ],
                temperature: 0.3,
                max_tokens:  4000
            })
        });

        if (!apiRes.ok) {
            const errBody = await apiRes.text();
            console.error('[OpenRouter error]', apiRes.status, errBody.slice(0, 200));
            return { answer: 'Ошибка AI сервиса. Попробуйте позже.', sources: [], success: false };
        }

        const data   = await apiRes.json();
        const answer = data.choices?.[0]?.message?.content || 'Ошибка получения ответа';

        return {
            answer,
            sources: ragResults.map(r => ({ title: r.source_title, url: r.source_url })),
            success: true
        };
    } catch (error) {
        console.error('[queryWithRAG error]', error.message);
        return { answer: 'Ошибка при поиске. Попробуйте позже.', sources: [], success: false };
    }
}

// ── Routes ──────────────────────────────────────────────────────────────────
app.get('/api/health', (req, res) => {
    res.json({
        status:    'ok',
        version:   '2.1.0',
        timestamp: new Date().toISOString(),
        rag:       'fast_rag.py',
        ai_key:    OPENROUTER_API_KEY ? 'set' : 'missing'
    });
});

app.post('/api/chat', async (req, res) => {
    const { messages, language = 'ru' } = req.body;
    if (!messages?.length) return res.status(400).json({ error: 'No messages' });

    const userQuery = messages[messages.length - 1].content;
    if (!userQuery?.trim()) return res.status(400).json({ error: 'Empty query' });

    const result = await queryWithRAG(userQuery.trim(), language);
    res.json(result);
});

// FIX 4: payment wired to FlittPayment
app.post('/api/create-checkout-session', async (req, res) => {
    const { tier = 'month', email } = req.body;

    const prices = { week: 50000, month: 200000, year: 1000000 }; // AMD in minor units (tiyn)
    const amount = prices[tier];
    if (!amount) return res.status(400).json({ error: 'Invalid tier' });

    if (!email) return res.status(400).json({ error: 'Email required' });

    try {
        const orderId = `ira-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
        const baseUrl = process.env.FRONTEND_URL || 'https://armenian-legal-ai.onrender.com';

        const checkoutUrl = await FlittPayment.createCheckoutSession({
            orderId,
            amount,
            currency:      'AMD',
            description:   `Iravaban AI — ${tier} subscription`,
            successUrl:    `${baseUrl}/payment-success?order=${orderId}`,
            cancelUrl:     `${baseUrl}/?payment=cancelled`,
            customerEmail: email
        });

        res.json({ url: checkoutUrl });
    } catch (err) {
        console.error('[Payment error]', err.message);
        res.status(500).json({ error: err.message || 'Payment failed' });
    }
});

// Flitt webhook — mark user as paid
app.post('/api/payment-webhook', express.raw({ type: '*/*' }), (req, res) => {
    try {
        const body = typeof req.body === 'string' ? JSON.parse(req.body) : req.body;
        console.log('[Flitt webhook]', JSON.stringify(body).slice(0, 300));
        // TODO: validate signature, update DB / Firebase
        res.json({ status: 'ok' });
    } catch (e) {
        res.status(400).json({ error: 'Bad webhook' });
    }
});

// Static files
app.use(express.static(path.join(__dirname, '..', 'frontend')));
app.get('*', (req, res) => {
    res.sendFile(path.join(__dirname, '..', 'frontend', 'index.html'));
});

// Daily parser cron
schedule.scheduleJob('0 3 * * *', () => {
    console.log(`[${new Date().toISOString()}] Running daily parser...`);
    const py = spawn('python3', [DAILY_PY]);
    py.stdout.on('data', d => process.stdout.write('[parser] ' + d));
    py.stderr.on('data', d => process.stderr.write('[parser ERR] ' + d));
    py.on('close', code => console.log(`[parser] exited ${code}`));
});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {
    console.log(`✅ Iravaban AI server on port ${PORT}`);
    console.log(`   OpenRouter key : ${OPENROUTER_API_KEY ? '✓' : '✗ MISSING!'}`);
    console.log(`   Parser dir     : ${PARSER_DIR}`);
    console.log(`   Frontend dir   : ${path.join(__dirname, '..', 'frontend')}`);
});
