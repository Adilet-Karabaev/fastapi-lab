let accessToken = localStorage.getItem("access_token") || "";
let refreshToken = localStorage.getItem("refresh_token") || "";

const $ = (id) => document.getElementById(id);

$("apiBase").value = localStorage.getItem("api_base") || (
  ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000"
    : `${window.location.protocol}//${window.location.hostname}:8000`
);
$("apiBase").onchange = () => localStorage.setItem("api_base", $("apiBase").value);

function apiBase() {
  return $("apiBase").value.replace(/\/$/, "");
}

function show(data) {
  $("output").textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
}

async function request(path, options = {}) {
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
    throw new Error(`HTTP ${response.status}`);
  }
  show(data || { status: response.status });
  return data;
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

$("registerBtn").onclick = async () => {
  const stamp = Date.now();
  const data = await request("/api/auth/register", {
    method: "POST",
    auth: false,
    body: JSON.stringify({
      email: `frontend_${stamp}@example.com`,
      password: $("password").value,
      full_name: "Frontend Demo User",
      company_name: "Frontend Demo Company",
    }),
  });
  saveTokens(data);
};

$("verifyBtn").onclick = () => request("/api/auth/verify-email", {
  method: "POST",
  auth: false,
  body: JSON.stringify({ token: $("verifyToken").value }),
});

$("loginBtn").onclick = async () => {
  const data = await request("/api/auth/login", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email: $("email").value, password: $("password").value }),
  });
  saveTokens(data);
};

$("passwordResetBtn").onclick = () => request("/api/auth/password-reset/request", {
  method: "POST",
  auth: false,
  body: JSON.stringify({ email: $("email").value }),
});

$("passwordResetConfirmBtn").onclick = () => request("/api/auth/password-reset/confirm", {
  method: "POST",
  auth: false,
  body: JSON.stringify({ token: $("resetToken").value, new_password: $("password").value }),
});

$("meBtn").onclick = () => request("/api/auth/me");

$("refreshBtn").onclick = async () => {
  const data = await request("/api/auth/refresh", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  saveTokens(data);
};

$("logoutBtn").onclick = async () => {
  await request("/api/auth/logout", {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  accessToken = "";
  refreshToken = "";
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
};

$("inventoryByLocationBtn").onclick = () => request(`/api/inventory/location/${$("locationId").value}`);

$("adjustBtn").onclick = () => request("/api/inventory/adjust", {
  method: "POST",
  body: JSON.stringify({
    inventory_item_id: Number($("sourceInventoryId").value),
    quantity_change: 5,
    reason: "Frontend demo adjustment",
    notes: "Added from frontend",
  }),
});

$("transferBtn").onclick = () => request("/api/inventory/transfer", {
  method: "POST",
  body: JSON.stringify({
    source_inventory_id: Number($("sourceInventoryId").value),
    destination_location_id: Number($("destinationLocationId").value),
    product_id: Number($("productId").value),
    quantity: Number($("quantity").value),
    reason: "Frontend demo transfer",
  }),
});

$("transactionsBtn").onclick = () => request(`/api/inventory/transactions/${$("sourceInventoryId").value}`);
$("forecastBtn").onclick = () => request(`/api/inventory/forecast/reorder-suggestions?tenant_id=${$("tenantId").value}`);
$("tenantsBtn").onclick = () => request("/api/tenants");
$("locationsBtn").onclick = () => request(`/api/locations/tenant/${$("tenantId").value}`);
$("productsBtn").onclick = () => request(`/api/products/tenant/${$("tenantId").value}`);

$("createProductBtn").onclick = () => request("/api/products", {
  method: "POST",
  body: JSON.stringify({
    tenant_id: Number($("tenantId").value),
    sku: `FRONT-${Date.now()}`,
    name: "Frontend Product",
    category: "finished_goods",
    unit_price: 100,
    unit_of_measure: "pcs",
  }),
});

$("createOrderBtn").onclick = async () => {
  const data = await request("/api/orders", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      location_id: Number($("locationId").value),
      order_type: "sales",
      lines: [{ product_id: Number($("productId").value), quantity: 1, unit_price: 100 }],
      notes: "Frontend demo order",
    }),
  });
  if (data.order_id) $("orderId").value = data.order_id;
};

$("createSupplierBtn").onclick = async () => {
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
  if (data.supplier_id) $("supplierId").value = data.supplier_id;
};

$("listSuppliersBtn").onclick = () => request("/api/suppliers");

$("purchaseOrderBtn").onclick = async () => {
  const data = await request(`/api/suppliers/${$("supplierId").value}/purchase-orders`, {
    method: "POST",
    body: JSON.stringify({
      tenant_id: Number($("tenantId").value),
      location_id: Number($("locationId").value),
      lines: [{ product_id: Number($("productId").value), quantity: 5, unit_price: 80 }],
      notes: "Frontend purchase order",
    }),
  });
  if (data.order_id) $("orderId").value = data.order_id;
};

$("reserveOrderBtn").onclick = () => request(`/api/orders/${$("orderId").value}/reserve`, { method: "POST" });
$("completeOrderBtn").onclick = () => request(`/api/orders/${$("orderId").value}/complete`, { method: "POST" });
$("auditBtn").onclick = () => request("/api/audit/summary");
$("jobBtn").onclick = () => request("/api/jobs/dead-stock-decay", { method: "POST" });
$("releaseReservationsBtn").onclick = () => request("/api/jobs/reservations/release-expired", { method: "POST" });
$("queueStatusBtn").onclick = () => request("/api/jobs/email-queue/status");
