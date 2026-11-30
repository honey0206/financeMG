const $ = (s, r = document) => r.querySelector(s);
const uid = p => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const today = () => iso(new Date());
const ym = d => d.slice(0, 7);
const fmt = (n, c) => { try { return new Intl.NumberFormat(undefined, { style: 'currency', currency: c || DB.settings.currency || 'INR' }).format(n || 0) } catch (e) { return (n || 0).toFixed(2) } };
const fdate = d => d ? new Date(d + 'T00:00:00').toLocaleDateString(undefined, { day: '2-digit', month: 'short', year: 'numeric' }) : '-';
const ml = k => new Date(k + '-01T00:00:00').toLocaleDateString(undefined, { month: 'short', year: '2-digit' });
let tt; function toast(m, bad) { const t = $('#toast'); t.textContent = m; t.className = 'show' + (bad ? ' bad' : ''); clearTimeout(tt); tt = setTimeout(() => t.className = '', 2600) }
function modal(h) { $('#modal').innerHTML = '<div class="dlg">' + h + '</div>'; $('#modal').classList.remove('hidden') }
function closeM() { $('#modal').classList.add('hidden') }
let CB; function confirmBox(msg, cb) { CB = cb; modal(`<h3>Please confirm</h3><p>${msg}</p><div class="row"><button class="btn" data-a="close">Cancel</button><button class="btn pri" data-a="ok">Confirm</button></div>`) }
function addF(s, f) {
    const d = new Date(s + 'T00:00:00'), day = d.getDate(), cap = () => new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
    if (f === 'daily') d.setDate(day + 1); else if (f === 'weekly') d.setDate(day + 7); else if (f === 'monthly') { d.setDate(1); d.setMonth(d.getMonth() + 1); d.setDate(Math.min(day, cap())) } else { d.setDate(1); d.setFullYear(d.getFullYear() + 1); d.setDate(Math.min(day, cap())) } return iso(d)
}
