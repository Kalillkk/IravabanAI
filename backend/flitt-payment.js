// backend/flitt-payment.js
// ══════════════════════════════════════════════════
// FIX: Правильный алгоритм подписи Fondy/Flitt:
//   SHA1( secret_key | sorted_value_1 | sorted_value_2 | ... )
//   (значения, отсортированные по имени ключа, НЕ "key=value")
// ══════════════════════════════════════════════════

const crypto = require('crypto');

const MERCHANT_ID = process.env.FLITT_MERCHANT_ID || '1549901';
const SECRET_KEY  = process.env.FLITT_SECRET_KEY  || 'test';
const API_URL     = 'https://pay.flitt.com/api';

class FlittPayment {
    // FIX: правильная подпись Fondy/Flitt
    // Алгоритм: SHA1( secret_key|val1|val2|... )
    // val-ы берутся из отсортированных по ключу пар (без пустых и 'signature')
    static generateSignature(data) {
        const SKIP = new Set(['signature', 'response_signature_string']);

        const filtered = Object.entries(data)
            .filter(([k, v]) => !SKIP.has(k) && v !== undefined && v !== '' && v !== null)
            .sort(([a], [b]) => a.localeCompare(b));        // сортировка по имени ключа

        const values = filtered.map(([, v]) => String(v));  // только значения
        const str    = [SECRET_KEY, ...values].join('|');   // secret_key|v1|v2|...

        return crypto.createHash('sha1').update(str).digest('hex');
    }

    static async createCheckoutSession(paymentData) {
        const {
            orderId,
            amount,
            currency,
            description,
            successUrl,
            cancelUrl,
            customerEmail
        } = paymentData;

        const requestData = {
            merchant_id:  String(MERCHANT_ID),
            order_id:     orderId,
            order_desc:   description,
            amount:       String(amount),   // в тиынах (AMD * 100 если нужно, проверьте)
            currency:     currency || 'AMD',
            response_url: successUrl,
            cancel_url:   cancelUrl,
            sender_email: customerEmail,
            version:      '1.0.1'
        };

        requestData.signature = this.generateSignature(requestData);

        const response = await fetch(`${API_URL}/checkout/url`, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify({ request: requestData })
        });

        if (!response.ok) {
            const txt = await response.text();
            throw new Error(`Flitt HTTP ${response.status}: ${txt.slice(0, 200)}`);
        }

        const result = await response.json();

        if (result.response?.response_status === 'success') {
            return result.response.checkout_url;
        }

        throw new Error(result.response?.error_message ||
                        result.response?.response_description ||
                        'Flitt: unknown error');
    }

    // Проверить подпись входящего webhook от Flitt
    static verifyWebhookSignature(data) {
        const incoming = data.signature;
        if (!incoming) return false;
        const expected = this.generateSignature(data);
        return incoming === expected;
    }
}

module.exports = FlittPayment;
