const element = (id) => document.getElementById(id);
const currency = new Intl.NumberFormat('en-IN', {style: 'currency', currency: 'INR'});
const money = paise => currency.format(paise / 100);
let requestNumber = 0;

function node(tag, text, className) {
    const result = document.createElement(tag);
    if (text !== undefined) result.textContent = text;
    if (className) result.className = className;
    return result;
}

function chart(field, title, values) {
    const card = node('article');
    card.append(node('h2', title));
    const entries = Object.entries(values);
    const timeSeries = field === 'month' || field === 'frequency';
    entries.sort((a, b) => timeSeries ? a[0].localeCompare(b[0]) : b[1] - a[1]);
    const maximum = entries.reduce((max, item) => Math.max(max, item[1]), 1);
    for (const [label, value] of field === 'product' ? entries.slice(0, 10) : entries) {
        const number = field === 'product' ? value + ' units' :
                       field === 'frequency' ? value + ' orders' : money(value);
        const line = node('div', undefined, 'row');
        line.append(node('span', label), node('strong', number));
        const track = node('div', undefined, 'track');
        const bar = node('div', undefined, 'bar');
        bar.style.width = (100 * value / maximum) + '%';
        track.append(bar);
        card.append(line, track);
    }
    return card;
}

async function showReport() {
    const current = ++requestNumber;
    const selection = element('runs').value || 'latest';
    try {
        const response = await fetch('/api/report?run=' + encodeURIComponent(selection));
        if (!response.ok) throw Error();
        const report = await response.json();
        if (current !== requestNumber) return;
        const totals = element('metrics');
        const charts = element('charts');
        totals.replaceChildren();
        charts.replaceChildren();
        element('source').textContent = report.dataset + ' | Processed ' + new Date(report.processed).toLocaleString();
        for (const [label, number] of [['Sales revenue', money(report.revenue)], ['Orders', report.orders],
                                      ['Average order value', money(report.revenue / report.orders)]]) {
            const card = node('article');
            card.append(node('small', label), node('b', number));
            totals.append(card);
        }
        for (const [field, title] of [['month', 'Monthly sales'], ['product', 'Top products by units'],
                                     ['region', 'Sales by region'], ['category', 'Sales by category'],
                                     ['frequency', 'Orders per month']]) {
            charts.append(chart(field, title, report[field] || {}));
        }
    } catch {
        if (current !== requestNumber) return;
        element('source').textContent = 'Report unavailable. Import an order CSV or refresh.';
        element('metrics').replaceChildren();
        element('charts').replaceChildren();
    }
}

async function refreshRuns() {
    const select = element('runs');
    select.replaceChildren(new Option('Latest report', 'latest'));
    try {
        const response = await fetch('/api/runs');
        if (response.ok) {
            for (const run of await response.json()) {
                select.add(new Option(run.dataset + ' | ' + new Date(run.processed).toLocaleString(), run.run));
            }
        }
    } finally {
        await showReport();
    }
}

element('upload').onchange = async event => {
    const input = event.target;
    const file = input.files[0];
    if (!file) return;
    input.disabled = true;
    element('source').textContent = 'Processing ' + file.name + '...';
    try {
        const response = await fetch('/api/import', {
            method: 'POST', body: file,
            headers: {'Content-Type': 'text/csv', 'X-Retail-Upload': '1',
                      'X-Filename': file.name.replace(/[^a-zA-Z0-9_. -]/g, '_')}
        });
        if (!response.ok) {
            const messages = {400: 'Check the CSV columns, quantities, prices and dates.',
                              409: 'Another import is running.', 413: 'Choose a CSV under 5 MB.'};
            throw Error(messages[response.status] || 'Import failed. Check the application log.');
        }
        await refreshRuns();
    } catch (error) {
        element('source').textContent = error.message;
    } finally {
        input.disabled = false;
        input.value = '';
    }
};
element('runs').onchange = showReport;
element('refresh').onclick = refreshRuns;
refreshRuns();
