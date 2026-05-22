let accessToken = localStorage.getItem("access_token") || "";
let refreshToken = localStorage.getItem("refresh_token") || "";

const DEPLOYED_API = "https://fastapi-lab-7pql.onrender.com";
const $ = (id) => document.getElementById(id);

const state = {
  tenantId: "",
  locationId: "",
  destinationLocationId: "",
  productId: "",
  inventoryId: "",
  supplierId: "",
  orderId: "",
};

$("apiBase").value = localStorage.getItem("api_base") || (
  ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000"
    : DEPLOYED_API
);
$("email").value = `demo${Date.now()}@example.com`;
$("apiBase").onchange = () => localStorage.setItem("api_base", $("apiBase").value);

function apiBase() {
  return $("apiBase").value.replace(/\/$/, "");
}

function show(data) {
  $("output").textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
}

function setLastAction(text) {
  $("lastAction").textContent = text;
}

function syncFields() {
  $("tenantId").value = state.tenantId || $("tenantId").value || "";
  $("locationId").value = state.locationId || $("locationId").value || "";
  $("destinationLocationId").value = state.destinationLocationId || $("destinationLocationId").value || "";
  $("productId").value = state.productId || $("productId").value || "";
  $("sourceInventoryId").value = state.inventoryId || $("sourceInventoryId").value || "";
  $("supplierId").value = state.supplierId || $("supplierId").value || "";
  $("orderId").value = state.orderId || $("orderId").value || "";
  $("tenantStatus").textContent = state.tenantId || "-";
}

function applyIds(data) {
  if (!data || typeof data !== "object") return;
  if (data.tenant_id) state.tenantId = String(data.tenant_id);
  if (data.location_id) state.locationId = String(data.location_id);
  if (data.product_id) state.productId = String(data.product_id);
  if (data.inventory_item_id) state.inventoryId = String(data.inventory_item_id);
  if (data.source_inventory_id) state.inventoryId = String(data.source_inventory_id);
  if (data.destination_inventory_id && !state.destinationInventoryId) {
    state.destinationInventoryId = String(data.destination_inventory_id);
  }
  if (data.supplier_id) state.supplierId = String(data.supplier_id);
  if (data.order_id) state.orderId = String(data.order_id);
  syncFields();
}

async function request(path, options = {}) {
  setLastAction(`${options.method || "GET"} ${path}`);
  show({ loading: `${options.method || "GET"} ${path}` });
  const headers = { ...(options.headers || {}) };
  if (options.body) headers["Content-Type"] = "application/json";
  if (accessToken && options.auth !== false) headers.Authorization = `Bearer ${accessToken}`;

  const response = await fetch(`${apiBase()}${path}`, { ...options, headers });
  const text = await response.text();
  let data = text;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!response.ok) {
    show({ status: response.status, error: data });
    throw new Error(data?.detail || `HTTP ${response.status}`);
  }
  applyIds(data);
  show(data || { status: response.status });
  return data;
}

function run(action) {
  return async () => {
    try {
      await action();
    } catch (error) {
      show({ error: error.message || String(error) });
    }
  };
}

function saveTokens(data) {
  if (data.access_token) {
    accessToken = data.access_token;
    localStorage.setItem("access_token", accessToken);
  }
  if (data.refresh_token) {
    refreshToken = data.refresh_token;
    localStorage.setItem("refresh_token", refreshToken);
  }
}

async function register() {
  const data = await request("/api/auth/register", {
    method: "POST",
    auth: false,
    body: JSON.stringify({
      email: $("email").value,
      password: $("password").value,
      full_name: "Frontend Demo User",
      company_name: "Frontend Demo Company",
    }),
  });
  saveTokens(data);
  $("sessionStatus").textContent = "Registered";
  return data;
}

async function login() {
  const data = await request("/api/auth/login", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email: $("email").value, password: $("password").value }),
  });
  saveTokens(data);
  $("sessionStatus").textContent = "Logged in";
  return data;
}

async function me() {
  const data = await request("/api/auth/me");
  state.tenantId = String(data.tenant_id);
  $("sessionStatus").textContent = `${data.email} (${data.role})`;
  syncFields();
  return data;
}

async function createWarehouses() {
  const stamp = Date.now();
  const first = await request("/api/locations", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      name: `Main Warehouse ${stamp}`,
      address: "Almaty Demo Street",
    }),
  });
  state.locationId = String(first.location_id);

  const second = await request("/api/locations", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      name: `Overflow Warehouse ${stamp}`,
      address: "Astana Demo Street",
    }),
  });
  state.destinationLocationId = String(second.location_id);
  syncFields();
  show({ main_location: first, destination_location: second });
}

async function createProduct() {
  const data = await request("/api/products", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      sku: `FRONT-${Date.now()}`,
      name: "Frontend Demo Product",
      category: "finished_goods",
      unit_price: 100,
      unit_of_measure: "pcs",
    }),
  });
  state.productId = String(data.product_id);
  syncFields();
  return data;
}

async function createInventory() {
  const data = await request("/api/inventory/items", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      location_id: Number($("locationId").value),
      product_id: Number($("productId").value),
      initial_quantity: 20,
    }),
  });
  state.inventoryId = String(data.inventory_item_id);
  syncFields();
  return data;
}

async function createSupplier() {
  const data = await request("/api/suppliers", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      name: `Frontend Supplier ${Date.now()}`,
      contact_email: $("supplierEmail").value,
      contact_phone: "+77000000000",
      address: "Frontend supplier address",
    }),
  });
  state.supplierId = String(data.supplier_id);
  syncFields();
  return data;
}

async function createPurchaseOrder() {
  const data = await request(`/api/suppliers/${$("supplierId").value}/purchase-orders`, {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      location_id: Number($("locationId").value),
      lines: [{ product_id: Number($("productId").value), quantity: 5, unit_price: 80 }],
      notes: "Frontend purchase order",
    }),
  });
  state.orderId = String(data.order_id);
  syncFields();
  return data;
}

async function createSalesOrder() {
  const data = await request("/api/orders", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      location_id: Number($("locationId").value),
      order_type: "sales",
      lines: [{ product_id: Number($("productId").value), quantity: 1, unit_price: 100 }],
      notes: "Frontend demo sales order",
    }),
  });
  state.orderId = String(data.order_id);
  syncFields();
  return data;
}

async function runFullDemo() {
  show({ started: "Running full LeanStock demo workflow" });
  await register();
  await me();
  await createWarehouses();
  await createProduct();
  await createInventory();
  await request("/api/inventory/adjust", {
    method: "POST",
    body: JSON.stringify({
      inventory_item_id: Number($("sourceInventoryId").value),
      quantity_change: 5,
      reason: "Frontend demo adjustment",
      notes: "Added from full demo",
    }),
  });
  await request("/api/inventory/transfer", {
    method: "POST",
    body: JSON.stringify({
      source_inventory_id: Number($("sourceInventoryId").value),
      destination_location_id: Number($("destinationLocationId").value),
      product_id: Number($("productId").value),
      quantity: Number($("quantity").value),
      reason: "Frontend full demo transfer",
    }),
  });
  await createSupplier();
  await createPurchaseOrder();
  await createSalesOrder();
  await request(`/api/orders/${$("orderId").value}/reserve`, { method: "POST" });
  await request(`/api/orders/${$("orderId").value}/complete`, { method: "POST" });
  const queue = await request("/api/jobs/email-queue/status");
  show({
    completed: true,
    tenant_id: $("tenantId").value,
    location_id: $("locationId").value,
    destination_location_id: $("destinationLocationId").value,
    product_id: $("productId").value,
    inventory_item_id: $("sourceInventoryId").value,
    supplier_id: $("supplierId").value,
    order_id: $("orderId").value,
    email_queue: queue,
  });
}

$("runDemoBtn").onclick = run(runFullDemo);
$("registerBtn").onclick = run(register);
$("loginBtn").onclick = run(login);
$("meBtn").onclick = run(me);
$("refreshBtn").onclick = run(async () => saveTokens(await request("/api/auth/refresh", {
  method: "POST",
  auth: false,
  body: JSON.stringify({ refresh_token: refreshToken }),
})));
$("logoutBtn").onclick = run(async () => {
  await request("/api/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: refreshToken }) });
  accessToken = "";
  refreshToken = "";
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  $("sessionStatus").textContent = "Logged out";
});
$("verifyBtn").onclick = run(() => request("/api/auth/verify-email", {
  method: "POST",
  auth: false,
  body: JSON.stringify({ token: $("verifyToken").value }),
}));
$("passwordResetBtn").onclick = run(() => request("/api/auth/password-reset/request", {
  method: "POST",
  auth: false,
  body: JSON.stringify({ email: $("email").value }),
}));
$("passwordResetConfirmBtn").onclick = run(() => request("/api/auth/password-reset/confirm", {
  method: "POST",
  auth: false,
  body: JSON.stringify({ token: $("resetToken").value, new_password: $("password").value }),
}));
$("createLocationBtn").onclick = run(createWarehouses);
$("createProductBtn").onclick = run(createProduct);
$("createInventoryBtn").onclick = run(createInventory);
$("adjustBtn").onclick = run(() => request("/api/inventory/adjust", {
  method: "POST",
  body: JSON.stringify({
    inventory_item_id: Number($("sourceInventoryId").value),
    quantity_change: 5,
    reason: "Frontend demo adjustment",
    notes: "Added from frontend",
  }),
}));
$("transferBtn").onclick = run(() => request("/api/inventory/transfer", {
  method: "POST",
  body: JSON.stringify({
    source_inventory_id: Number($("sourceInventoryId").value),
    destination_location_id: Number($("destinationLocationId").value),
    product_id: Number($("productId").value),
    quantity: Number($("quantity").value),
    reason: "Frontend demo transfer",
  }),
}));
$("inventoryByLocationBtn").onclick = run(() => request(`/api/inventory/location/${$("locationId").value}`));
$("transactionsBtn").onclick = run(() => request(`/api/inventory/transactions/${$("sourceInventoryId").value}`));
$("forecastBtn").onclick = run(() => request(`/api/inventory/forecast/reorder-suggestions?tenant_id=${$("tenantId").value}`));
$("createSupplierBtn").onclick = run(createSupplier);
$("purchaseOrderBtn").onclick = run(createPurchaseOrder);
$("createOrderBtn").onclick = run(createSalesOrder);
$("reserveOrderBtn").onclick = run(() => request(`/api/orders/${$("orderId").value}/reserve`, { method: "POST" }));
$("completeOrderBtn").onclick = run(() => request(`/api/orders/${$("orderId").value}/complete`, { method: "POST" }));
$("listSuppliersBtn").onclick = run(() => request("/api/suppliers"));
$("auditBtn").onclick = run(() => request("/api/audit/summary"));
$("jobBtn").onclick = run(() => request("/api/jobs/dead-stock-decay", { method: "POST" }));
$("releaseReservationsBtn").onclick = run(() => request("/api/jobs/reservations/release-expired", { method: "POST" }));
$("queueStatusBtn").onclick = run(() => request("/api/jobs/email-queue/status"));

syncFields();
show({ ready: true, api_url: apiBase(), message: "Frontend loaded. Click Run Full Demo." });
