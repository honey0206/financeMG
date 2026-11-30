const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[c]));
const money = v => new Intl.NumberFormat("en-IN", { style:"currency", currency:"INR", maximumFractionDigits:2 }).format(v || 0);
const today = () => new Date().toISOString().slice(0,10);
const currentMonth = () => new Date().toISOString().slice(0,7);
const navItems = [
  ["dashboard","Dashboard"],["transactions","Transactions"],["accounts","Accounts"],
  ["categories","Categories"],["budgets","Budgets"],["reports","Reports"]
];
let currentView = "dashboard";
const charts = [];

async function api(path, options={}) {
  const response = await fetch(path, {
    ...options,
    headers: {"Content-Type":"application/json", ...(options.headers || {})}
  });
  if (response.status === 401) window.location.replace("/login");
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

function toast(message, bad=false) {
  const el = $("#toast");
  el.textContent = message;
  el.className = "toast show" + (bad ? " bad" : "");
  setTimeout(() => el.className = "toast", 2600);
}
function closeModal() { $("#modal").classList.add("hidden"); }
function modal(title, body) {
  $("#modalCard").innerHTML = `<div class="modal-head"><h2>${esc(title)}</h2><button class="icon-btn" id="closeModal">×</button></div>${body}`;
  $("#modal").classList.remove("hidden");
  $("#closeModal").onclick = closeModal;
}
function confirmDelete(message, action) {
  modal("Confirm deletion", `<p>${esc(message)}</p><div class="actions"><button class="btn secondary" id="cancelDelete">Cancel</button><button class="btn danger" id="confirmDelete">Delete</button></div>`);
  $("#cancelDelete").onclick = closeModal;
  $("#confirmDelete").onclick = async () => {
    try { await action(); closeModal(); toast("Deleted successfully"); await navigate(currentView); }
    catch (e) { toast(e.message, true); }
  };
}
function field(label, name, type="text", value="", extra="", options=null) {
  const attrs = `id="${name}" name="${name}" ${extra}`;
  const control = options
    ? `<select ${attrs}>${options.map(o => `<option value="${esc(o.value)}" ${String(o.value)===String(value)?"selected":""}>${esc(o.label)}</option>`).join("")}</select>`
    : `<input ${attrs} type="${type}" value="${esc(value)}">`;
  return `<label class="form-field"><span>${esc(label)}</span>${control}</label>`;
}
function table(headers, rows, empty="No records found") {
  if (!rows.length) return `<div class="empty">${esc(empty)}</div>`;
  return `<div class="table-wrap"><table><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}
function destroyCharts() { charts.splice(0).forEach(c => c.destroy()); }
function makeChart(id, type, labels, datasets, options={}) {
  if (!window.Chart) return;
  const canvas = document.getElementById(id);
  if (canvas) charts.push(new Chart(canvas, {type, data:{labels,datasets}, options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"bottom"}},...options}}));
}

async function navigate(view) {
  currentView = view;
  destroyCharts();
  $("#pageTitle").textContent = navItems.find(x => x[0]===view)?.[1] || "Ledger";
  document.querySelectorAll("#nav button").forEach(b => b.classList.toggle("active", b.dataset.view===view));
  $("#content").innerHTML = `<div class="loading">Loading ${esc(view)}...</div>`;
  try {
    if (view === "dashboard") await renderDashboard();
    if (view === "transactions") await renderTransactions();
    if (view === "accounts") await renderAccounts();
    if (view === "categories") await renderCategories();
    if (view === "budgets") await renderBudgets();
    if (view === "reports") await renderReports();
  } catch (e) { $("#content").innerHTML = `<div class="empty error-box">${esc(e.message)}</div>`; }
}

async function renderDashboard() {
  const month = currentMonth();
  const [data, budgets] = await Promise.all([
    api(`/api/dashboard?month=${month}`),
    api(`/api/budgets/utilization?month=${month}`)
  ]);
  $("#content").innerHTML = `
    <div class="stats-grid">
      ${stat("Total Balance", money(data.balance))}
      ${stat("Total Income", money(data.income), "positive")}
      ${stat("Total Expenses", money(data.expenses), "negative")}
      ${stat("Remaining Monthly Budget", money(data.remaining_budget))}
    </div>
    <div class="grid-two">
      <section class="card"><div class="card-title"><h2>Recent Transactions</h2></div>
        ${table(["Date","Description","Category","Account","Amount"], data.recent_transactions.map(t => `<tr>
          <td>${esc(t.transaction_date)}</td><td>${esc(t.description || "-")}</td>
          <td>${esc(t.category_name)}</td><td>${esc(t.account_name)}</td>
          <td class="${t.category_type==="Income"?"positive":"negative"}">${t.category_type==="Income"?"+":"-"}${money(t.amount)}</td>
        </tr>`))}
      </section>
      <section class="card"><div class="card-title"><h2>Monthly Budget</h2></div>
        ${budgets.length ? budgets.map(b => budgetBar(b)).join("") : `<div class="empty">No budgets set for ${esc(month)}</div>`}
      </section>
    </div>`;
}
function stat(label, value, cls="") { return `<section class="stat-card"><span>${esc(label)}</span><strong class="${cls}">${esc(value)}</strong></section>`; }
function budgetBar(b) {
  const pct = b.budget_amount ? Math.round(b.actual_expenses/b.budget_amount*100) : 0;
  return `<div class="budget-row"><div><span>${esc(b.category_name || "Overall budget")}</span><b>${pct}%</b></div><div class="progress"><i style="width:${Math.min(pct,100)}%" class="${pct>=100?"over":pct>=80?"warning":""}"></i></div><small>${money(b.actual_expenses)} of ${money(b.budget_amount)} · ${esc(b.status)}</small></div>`;
}

async function renderTransactions() {
  const [transactions,categories,accounts] = await Promise.all([
    api("/api/transactions"), api("/api/categories"), api("/api/accounts")
  ]);
  $("#content").innerHTML = `
    <div class="toolbar">
      <div class="filters">
        <input id="txSearch" type="search" placeholder="Search transactions">
        <select id="txType"><option value="">All types</option><option>Income</option><option>Expense</option></select>
        <select id="txCategory"><option value="">All categories</option>${categories.map(c=>`<option value="${c.category_id}">${esc(c.category_name)}</option>`).join("")}</select>
        <select id="txAccount"><option value="">All accounts</option>${accounts.map(a=>`<option value="${a.account_id}">${esc(a.account_name)}</option>`).join("")}</select>
        <input id="txMonth" type="month">
      </div>
      <button class="btn primary" id="addTransaction">Add transaction</button>
    </div>
    <section class="card"><div id="transactionTable"></div></section>`;
  function draw(rows=transactions) {
    $("#transactionTable").innerHTML = table(["ID","Date","Description","Category","Account","Type","Amount","Actions"], rows.map(t => `<tr>
      <td>${t.transaction_id}</td><td>${esc(t.transaction_date)}</td><td>${esc(t.description || "-")}</td>
      <td>${esc(t.category_name)}</td><td>${esc(t.account_name)}</td><td><span class="pill ${t.type==="Income"?"income":"expense"}">${esc(t.type)}</span></td>
      <td class="${t.type==="Income"?"positive":"negative"}">${t.type==="Income"?"+":"-"}${money(t.amount)}</td>
      <td><div class="table-actions"><button class="btn sm" data-edit-tx="${t.transaction_id}">Edit</button><button class="btn sm danger-text" data-delete-tx="${t.transaction_id}">Delete</button></div></td>
    </tr>`));
  }
  draw();
  async function filterTransactions() {
    const params = new URLSearchParams();
    if ($("#txSearch").value) params.set("q",$("#txSearch").value);
    if ($("#txType").value) params.set("type",$("#txType").value);
    if ($("#txCategory").value) params.set("category_id",$("#txCategory").value);
    if ($("#txAccount").value) params.set("account_id",$("#txAccount").value);
    if ($("#txMonth").value) params.set("month",$("#txMonth").value);
    draw(await api("/api/transactions?"+params));
  }
  document.querySelectorAll("#txSearch,#txType,#txCategory,#txAccount,#txMonth").forEach(el => el.addEventListener("change",filterTransactions));
  $("#txSearch").addEventListener("input",filterTransactions);
  $("#addTransaction").onclick = () => openTransaction(categories,accounts);
  $("#transactionTable").onclick = e => {
    if (e.target.dataset.editTx) openTransaction(categories,accounts,e.target.dataset.editTx);
    if (e.target.dataset.deleteTx) confirmDelete("Delete this transaction?", () => api(`/api/transactions/${e.target.dataset.deleteTx}`,{method:"DELETE"}));
  };
}

async function openTransaction(categories, accounts, id=null) {
  let value = {amount:"",transaction_date:today(),description:"",account_id:accounts[0]?.account_id||"",category_id:"",type:"Expense"};
  if (id) {
    value = await api(`/api/transactions/${id}`);
  }
  function categoryOptions(type) {
    return categories.filter(c => c.category_type===type).map(c => ({value:c.category_id,label:c.category_name}));
  }
  const accountOptions = accounts.map(a => ({value:a.account_id,label:a.account_name}));
  const typeOptions = [{value:"Income",label:"Income"},{value:"Expense",label:"Expense"}];
  modal(id?"Edit transaction":"Add transaction", `<form id="transactionForm">
    <div class="form-grid">
      ${field("Transaction type","type","text",value.type||"Expense","",typeOptions)}
      ${field("Amount","amount","number",value.amount||"","min=\"0.01\" step=\"0.01\" required")}
      ${field("Date","transaction_date","date",value.transaction_date||today(),"required")}
      ${field("Account","account_id","text",value.account_id,"",accountOptions)}
      ${field("Category","category_id","text",value.category_id,"",categoryOptions(value.type||"Expense"))}
      ${field("Description","description","text",value.description||"","","")}
    </div><div class="actions"><button type="button" class="btn secondary" id="cancelTx">Cancel</button><button class="btn primary">Save transaction</button></div>
  </form>`);
  $("#cancelTx").onclick = closeModal;
  const form = $("#transactionForm");
  form.type.onchange = () => {
    form.category_id.innerHTML = categoryOptions(form.type.value).map(o => `<option value="${o.value}">${esc(o.label)}</option>`).join("");
  };
  form.onsubmit = async e => {
    e.preventDefault();
    const payload = {
      amount:Number(form.amount.value), transaction_date:form.transaction_date.value,
      account_id:Number(form.account_id.value), category_id:Number(form.category_id.value),
      description:form.description.value
    };
    try {
      await api(id?`/api/transactions/${id}`:"/api/transactions", {method:id?"PUT":"POST",body:JSON.stringify(payload)});
      closeModal(); toast("Transaction saved"); await navigate("transactions");
    } catch(e) { toast(e.message,true); }
  };
}

async function renderAccounts() {
  const accounts = await api("/api/accounts");
  $("#content").innerHTML = `<div class="toolbar"><div></div><button class="btn primary" id="addAccount">Add account</button></div>
    <div class="card-grid">${accounts.map(a => `<section class="card account-card">
      <span class="pill">${esc(a.account_type)}</span><h2>${esc(a.account_name)}</h2>
      <strong>${money(a.current_balance)}</strong><small>Opening balance: ${money(a.opening_balance)}</small>
      <div class="actions"><button class="btn sm" data-edit-account="${a.account_id}">Edit</button><button class="btn sm danger-text" data-delete-account="${a.account_id}">Delete</button></div>
    </section>`).join("") || `<div class="empty">No accounts found</div>`}</div>`;
  $("#addAccount").onclick = () => openAccount(accounts);
  $("#content").onclick = e => {
    if (e.target.dataset.editAccount) openAccount(accounts,e.target.dataset.editAccount);
    if (e.target.dataset.deleteAccount) confirmDelete("Delete this account? Accounts with transactions cannot be deleted.", () => api(`/api/accounts/${e.target.dataset.deleteAccount}`,{method:"DELETE"}));
  };
}
function openAccount(accounts,id=null) {
  const a = accounts.find(x => String(x.account_id)===String(id)) || {account_name:"",account_type:"Bank",opening_balance:0};
  modal(id?"Edit account":"Add account", `<form id="accountForm"><div class="form-grid">
    ${field("Account name","account_name","text",a.account_name,"required")}
    ${field("Account type","account_type","text",a.account_type,"",[
      {value:"Cash",label:"Cash"},{value:"Bank",label:"Bank"},{value:"Savings",label:"Savings"},{value:"Other",label:"Other"}
    ])}
    ${field("Opening balance","opening_balance","number",a.opening_balance,"min=\"0\" step=\"0.01\" required")}
  </div><div class="actions"><button type="button" class="btn secondary" id="cancelAccount">Cancel</button><button class="btn primary">Save account</button></div></form>`);
  $("#cancelAccount").onclick = closeModal;
  $("#accountForm").onsubmit = async e => {
    e.preventDefault();
    const f=e.target;
    const payload={account_name:f.account_name.value.trim(),account_type:f.account_type.value,opening_balance:Number(f.opening_balance.value)};
    try { await api(id?`/api/accounts/${id}`:"/api/accounts",{method:id?"PUT":"POST",body:JSON.stringify(payload)}); closeModal();toast("Account saved");await navigate("accounts"); }
    catch(e) { toast(e.message,true); }
  };
}

async function renderCategories() {
  const categories = await api("/api/categories");
  const income=categories.filter(c=>c.category_type==="Income"), expense=categories.filter(c=>c.category_type==="Expense");
  function block(title,list) {
    return `<section class="card"><div class="card-title"><h2>${title}</h2></div>${list.length?list.map(c=>`<div class="list-row"><span>${esc(c.category_name)}</span><div><button class="btn sm" data-edit-category="${c.category_id}">Edit</button><button class="btn sm danger-text" data-delete-category="${c.category_id}">Delete</button></div></div>`).join(""):`<div class="empty">No categories</div>`}</section>`;
  }
  $("#content").innerHTML=`<div class="toolbar"><div></div><button class="btn primary" id="addCategory">Add category</button></div><div class="grid-two">${block("Income categories",income)}${block("Expense categories",expense)}</div>`;
  $("#addCategory").onclick=()=>openCategory(categories);
  $("#content").onclick=e=>{
    if(e.target.dataset.editCategory)openCategory(categories,e.target.dataset.editCategory);
    if(e.target.dataset.deleteCategory)confirmDelete("Delete this category? Categories used by transactions or budgets cannot be deleted.",()=>api(`/api/categories/${e.target.dataset.deleteCategory}`,{method:"DELETE"}));
  };
}
function openCategory(categories,id=null) {
  const c=categories.find(x=>String(x.category_id)===String(id))||{category_name:"",category_type:"Expense"};
  modal(id?"Edit category":"Add category",`<form id="categoryForm"><div class="form-grid">
    ${field("Category name","category_name","text",c.category_name,"required")}
    ${field("Category type","category_type","text",c.category_type,"",[ {value:"Income",label:"Income"},{value:"Expense",label:"Expense"} ])}
  </div><div class="actions"><button type="button" class="btn secondary" id="cancelCategory">Cancel</button><button class="btn primary">Save category</button></div></form>`);
  $("#cancelCategory").onclick=closeModal;
  $("#categoryForm").onsubmit=async e=>{
    e.preventDefault();const f=e.target,p={category_name:f.category_name.value.trim(),category_type:f.category_type.value};
    try{await api(id?`/api/categories/${id}`:"/api/categories",{method:id?"PUT":"POST",body:JSON.stringify(p)});closeModal();toast("Category saved");await navigate("categories");}catch(e){toast(e.message,true);}
  };
}

async function renderBudgets() {
  const month=currentMonth();
  const [budgets,categories]=await Promise.all([api(`/api/budgets/utilization?month=${month}`),api("/api/categories")]);
  $("#content").innerHTML=`<div class="toolbar"><div class="filters"><input id="budgetMonth" type="month" value="${month}"></div><button class="btn primary" id="addBudget">Add budget</button></div>
    <section class="card"><div id="budgetTable"></div></section>`;
  async function draw(m) {
    const rows=await api(`/api/budgets/utilization?month=${m}`);
    $("#budgetTable").innerHTML=table(["Month","Category","Allocated","Actual expenses","Remaining","Used","Status","Actions"],rows.map(b=>`<tr><td>${esc(String(b.budget_month).slice(0,7))}</td><td>${esc(b.category_name||"Overall")}</td><td>${money(b.budget_amount)}</td><td>${money(b.actual_expenses)}</td><td>${money(b.remaining_budget)}</td><td>${b.percentage_used}%</td><td><span class="pill ${b.status==="Budget Exceeded"?"expense":"income"}">${esc(b.status)}</span></td><td><button class="btn sm" data-edit-budget="${b.budget_id}">Edit</button><button class="btn sm danger-text" data-delete-budget="${b.budget_id}">Delete</button></td></tr>`));
  }
  draw(month);
  $("#budgetMonth").onchange=e=>draw(e.target.value);
  $("#addBudget").onclick=()=>openBudget(categories,$("#budgetMonth").value);
  $("#budgetTable").onclick=e=>{
    if(e.target.dataset.editBudget)openBudget(categories,$("#budgetMonth").value,e.target.dataset.editBudget);
    if(e.target.dataset.deleteBudget)confirmDelete("Delete this budget?",()=>api(`/api/budgets/${e.target.dataset.deleteBudget}`,{method:"DELETE"}));
  };
}
async function openBudget(categories,month,id=null) {
  let value={budget_month:month,budget_amount:"",category_id:""};
  if(id){
    const all=await api("/api/budgets");value=all.find(b=>String(b.budget_id)===String(id))||value;
  }
  const expense=categories.filter(c=>c.category_type==="Expense").map(c=>({value:c.category_id,label:c.category_name}));
  modal(id?"Edit budget":"Add budget",`<form id="budgetForm"><div class="form-grid">
    ${field("Month","budget_month","month",String(value.budget_month).slice(0,7),"required")}
    ${field("Budget type","budget_type","text","", "",[{value:"overall",label:"Overall monthly budget"},...expense.map(o=>({value:String(o.value),label:`Category: ${o.label}`}))])}
    ${field("Budget amount","budget_amount","number",value.budget_amount,"min=\"0.01\" step=\"0.01\" required")}
  </div><div class="actions"><button type="button" class="btn secondary" id="cancelBudget">Cancel</button><button class="btn primary">Save budget</button></div></form>`);
  const form=$("#budgetForm");
  if(value.category_id)form.budget_type.value=String(value.category_id);
  $("#cancelBudget").onclick=closeModal;
  form.onsubmit=async e=>{
    e.preventDefault();
    const p={budget_month:form.budget_month.value,budget_amount:Number(form.budget_amount.value),category_id:form.budget_type.value==="overall"?null:Number(form.budget_type.value)};
    try{await api(id?`/api/budgets/${id}`:"/api/budgets",{method:id?"PUT":"POST",body:JSON.stringify(p)});closeModal();toast("Budget saved");await navigate("budgets");}catch(e){toast(e.message,true);}
  };
}

async function renderReports() {
  const year=new Date().getFullYear();
  $("#content").innerHTML=`<div class="toolbar"><div class="filters"><input id="reportMonth" type="month"><input id="reportYear" type="number" value="${year}" min="2000" max="2100"></div><button class="btn primary" id="loadReport">View report</button></div><div id="reportOutput"></div>`;
  $("#loadReport").onclick=loadReport;
  await loadReport();
}
async function loadReport(){
  const month=$("#reportMonth").value,year=$("#reportYear").value;
  const params=new URLSearchParams(month?{month}:{year});
  const r=await api("/api/reports?"+params);
  $("#reportOutput").innerHTML=`<div class="stats-grid">${stat("Monthly Income",money(r.income),"positive")}${stat("Monthly Expenses",money(r.expenses),"negative")}${stat("Monthly Savings",money(r.savings))}</div>
    <div class="grid-two"><section class="card"><div class="card-title"><h2>Category-wise expenses</h2></div><div class="chart-box"><canvas id="expenseChart"></canvas></div></section>
    <section class="card"><div class="card-title"><h2>Income vs expense</h2></div><div class="chart-box"><canvas id="monthlyChart"></canvas></div></section></div>
    <section class="card"><div class="card-title"><h2>Account-wise balances</h2></div>${table(["Account","Opening balance","Current balance"],r.accounts.map(a=>`<tr><td>${esc(a.account_name)}</td><td>${money(a.opening_balance)}</td><td>${money(a.current_balance)}</td></tr>`))}</section>`;
  const expenseLabels=r.category_expenses.map(x=>x.category_name),expenseValues=r.category_expenses.map(x=>x.total);
  makeChart("expenseChart","doughnut",expenseLabels,[{data:expenseValues,backgroundColor:["#2f6f64","#4b7db8","#c2873a","#bd6a62","#7a8f50","#8a6bb0"]}]);
  const months=[...new Set(r.monthly.map(x=>x.month))];
  makeChart("monthlyChart","bar",months,[{label:"Income",data:months.map(m=>r.monthly.find(x=>x.month===m&&x.category_type==="Income")?.total||0),backgroundColor:"#4d8c79"},{label:"Expenses",data:months.map(m=>r.monthly.find(x=>x.month===m&&x.category_type==="Expense")?.total||0),backgroundColor:"#c66b62"}]);
}

$("#nav").innerHTML=navItems.map(([v,t])=>`<button data-view="${v}">${esc(t)}</button>`).join("");
$("#nav").onclick=e=>{if(e.target.dataset.view)navigate(e.target.dataset.view)};
$("#menuButton").onclick=()=>document.querySelector(".sidebar").classList.toggle("open");
$("#themeButton").onclick=()=>{document.documentElement.classList.toggle("dark");localStorage.setItem("ledger_theme",document.documentElement.classList.contains("dark")?"dark":"light");};
if(localStorage.getItem("ledger_theme")==="dark")document.documentElement.classList.add("dark");
document.addEventListener("keydown",e=>{if(e.key==="Escape")closeModal();});
$("#modal").addEventListener("click",e=>{if(e.target.id==="modal")closeModal();});
$("#logoutButton").onclick=async()=>{
  try { await api("/api/auth/logout",{method:"POST"}); window.location.replace("/login"); }
  catch(e) { toast(e.message,true); }
};
api("/api/auth/me").then(user=>{$("#currentUser").textContent=user.name;}).catch(()=>{});
navigate("dashboard");
