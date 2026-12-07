const cart = JSON.parse(localStorage.getItem('vajra_cart') || '{}');

function saveCart() {
 localStorage.setItem('vajra_cart', JSON.stringify(cart));
}

function updateCartBadge() {
 const badge = document.getElementById('cart-count');
 if (badge) {
  badge.textContent = Object.values(cart).reduce((sum, item) => sum + item.qty, 0);
 }
}
function addToCart(id,name,price,stock){
 stock = Number(stock);
 if (!Number.isInteger(stock) || stock < 1) {
  alert('This product is currently out of stock.');
  return;
 }
 if (!cart[id]) cart[id]={id,name,price,qty:0,stock};
 if (cart[id].qty >= cart[id].stock) {
  alert('Only ' + cart[id].stock + ' units are available.');
  return;
 }
 cart[id].qty++;
 saveCart();
 renderCart();
}
function changeQty(id,delta){
 if(!cart[id])return;
 if(delta > 0 && cart[id].qty >= cart[id].stock){
  alert('Only ' + cart[id].stock + ' units are available.');
  return;
 }
 cart[id].qty+=delta;
 if(cart[id].qty<=0)delete cart[id];
 saveCart();
 renderCart();
}
function renderCart(){
 saveCart();
 updateCartBadge();
 const items = Object.values(cart);
 const lines = document.getElementById('cart-lines');
 const total = document.getElementById('total');
 if (lines) {
  lines.innerHTML = items.length
   ? items.map(x => `<div class="cart-line"><span>${x.name} × ${x.qty}</span><span><button type="button" class="qty" onclick="changeQty(${x.id},-1)">−</button> <button type="button" class="qty" onclick="changeQty(${x.id},1)">+</button> ₹${(x.price*x.qty).toFixed(2)}</span></div>`).join('')
   : 'Your cart is empty.';
 }
 if (total) total.textContent = '₹' + items.reduce((sum,x) => sum+x.price*x.qty,0).toFixed(2);
}
renderCart();

const searchInput = document.getElementById('search');
if (searchInput) searchInput.addEventListener('input',filterProducts);
const categorySelect = document.getElementById('category');
if (categorySelect) categorySelect.addEventListener('change',filterProducts);
function filterProducts(){
 const search = document.getElementById('search');
 const category = document.getElementById('category');
 if (!search || !category) return;
 const q=search.value.toLowerCase();
 const c=category.value;
 document.querySelectorAll('.product').forEach(p=>{
  p.hidden=!(p.dataset.name.includes(q)&&(!c||p.dataset.category===c));
 });
 document.querySelectorAll('.category-chip').forEach(b=>{
  b.classList.toggle('active',b.dataset.categoryFilter===c);
 });
}
document.querySelectorAll('.category-chip').forEach(b=>{
 b.addEventListener('click',()=>{
  const category = document.getElementById('category');
  if (!category) return;
  category.value=b.dataset.categoryFilter;
  filterProducts();
 });
});
document.querySelectorAll('input[name="payment_method"]').forEach(r=>{
 r.addEventListener('change',()=>{
  document.getElementById('upi-info').hidden =
   document.querySelector('input[name="payment_method"]:checked').value !== 'UPI';
 });
});

let paymentCheckTimer = null;

async function checkPaymentStatus(orderId, phone, result) {
 try {
  const response = await fetch('/order-payment-status', {
   method: 'POST',
   headers: {'Content-Type': 'application/json'},
   body: JSON.stringify({order_id: orderId, phone: phone})
  });
  const data = await response.json();

  if (response.ok && data.payment_status === 'Paid') {
   if (paymentCheckTimer) clearInterval(paymentCheckTimer);
   paymentCheckTimer = null;
   result.textContent = 'Payment received! Your delivery partner will reach you within 15 minutes.';
   result.style.color = 'green';
  }
 } catch (error) {
  console.log('Payment status check will retry.');
 }
}


const SORABA_LAT = 14.38140;
const SORABA_LON = 75.09440;
const DELIVERY_RADIUS_KM = 5;

function sorabaDistance(lat, lon) {
 const rad = n => n * Math.PI / 180;
 const dLat = rad(lat - SORABA_LAT);
 const dLon = rad(lon - SORABA_LON);
 const a = Math.sin(dLat/2)**2 +
  Math.cos(rad(SORABA_LAT)) * Math.cos(rad(lat)) *
  Math.sin(dLon/2)**2;
 return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
}

function requestDeliveryLocation() {
 const headerStatus = document.getElementById('header-location-status');
 const headerLabel = document.getElementById('header-location-label');
 const checkoutStatus = document.getElementById('location-status');
 const headerButton = document.getElementById('header-location-button');
 const checkoutButton = document.getElementById('get-location');

 if (!navigator.geolocation) {
  if (headerStatus) headerStatus.textContent = 'GPS not supported.';
  if (checkoutStatus) checkoutStatus.textContent = 'GPS not supported.';
  return;
 }

 if (headerStatus) headerStatus.textContent = 'Detecting your location...';
 if (checkoutStatus) checkoutStatus.textContent = 'Detecting your location...';
 if (headerButton) headerButton.disabled = true;
 if (checkoutButton) checkoutButton.disabled = true;

 navigator.geolocation.getCurrentPosition(position => {
  const lat = position.coords.latitude;
  const lon = position.coords.longitude;
  const distance = sorabaDistance(lat, lon);
  const inside = distance <= DELIVERY_RADIUS_KM;

  const latInput = document.getElementById('latitude');
  const lonInput = document.getElementById('longitude');
  if (latInput) latInput.value = lat;
  if (lonInput) lonInput.value = lon;

  const message = inside
   ? 'Delivering • ' + distance.toFixed(2) + ' km from Soraba centre'
   : 'Not Delivering Area • ' + distance.toFixed(2) + ' km from Soraba centre';

  if (headerLabel) headerLabel.textContent = inside ? 'Delivering' : 'Not Delivering Area';
  if (headerStatus) headerStatus.textContent = message;
  if (checkoutStatus) checkoutStatus.textContent = message;

  if (headerButton) headerButton.disabled = false;
  if (checkoutButton) checkoutButton.disabled = false;
 }, error => {
  const message = error.code === 1
   ? 'Location permission denied. Please allow GPS.'
   : 'Unable to detect location. Please try again.';
  if (headerStatus) headerStatus.textContent = message;
  if (checkoutStatus) checkoutStatus.textContent = message;
  if (headerButton) headerButton.disabled = false;
  if (checkoutButton) checkoutButton.disabled = false;
 }, {enableHighAccuracy:true, timeout:15000, maximumAge:0});
}

const headerLocationButton = document.getElementById('header-location-button');
if (headerLocationButton) {
 headerLocationButton.addEventListener('click', requestDeliveryLocation);
}

const locationButton = document.getElementById('get-location');
if (locationButton) {
 locationButton.addEventListener('click', requestDeliveryLocation);
}


// LOAD CUSTOMER SAVED ADDRESSES IN CHECKOUT
(function () {
 const select = document.getElementById('saved-address-select');
 const status = document.getElementById('saved-address-status');
 if (!select) return;

 let addresses = [];

 function applyAddress(id) {
  const a = addresses.find(x => String(x.id) === String(id));
  if (!a) return;

  const addressField = document.querySelector('#checkout [name="address"]');
  const latField = document.getElementById('latitude');
  const lonField = document.getElementById('longitude');

  const parts = [
   a.address_line, a.landmark, a.city, a.pincode
  ].filter(Boolean);

  if (addressField) addressField.value = parts.join(', ');
  if (latField) latField.value = a.latitude ?? '';
  if (lonField) lonField.value = a.longitude ?? '';

  if (status) {
   status.textContent = a.latitude != null && a.longitude != null
    ? 'Selected: ' + a.label + ' address. Saved GPS location loaded.'
    : 'Selected: ' + a.label + '. Please share GPS location before ordering.';
  }

  const nameField = document.querySelector('#checkout [name="customer"]');
  const phoneField = document.querySelector('#checkout [name="phone"]');

  if (nameField) nameField.value = a.recipient_name || nameField.value;
  if (phoneField) phoneField.value = a.phone || phoneField.value;
 }

 async function loadAddresses() {
  try {
   const response = await fetch('/customer/address-list', {cache: 'no-store'});
   const data = await response.json();

   if (!response.ok) throw new Error(data.error || 'Could not load addresses.');

   addresses = data.addresses || [];
   select.replaceChildren();

   if (!addresses.length) {
    const option = document.createElement('option');
    option.value = '';
    option.textContent = 'No saved addresses — add an address';
    select.appendChild(option);
    if (status) status.textContent = 'Please add a saved address in Profile → Saved Addresses.';
    return;
   }

   addresses.forEach(a => {
    const option = document.createElement('option');
    option.value = a.id;
    option.textContent = (a.is_default ? '⭐ ' : '') +
     a.label + ' — ' + a.address_line + ', ' + a.city;
    select.appendChild(option);
   });

   const defaultAddress = addresses.find(a => a.is_default) || addresses[0];
   select.value = String(defaultAddress.id);
   applyAddress(defaultAddress.id);

  } catch (error) {
   if (status) status.textContent = 'Could not load saved addresses. Please try again.';
   console.log('Saved address loading failed.');
  }
 }

 select.addEventListener('change', () => applyAddress(select.value));
 loadAddresses();
})();

const checkoutForm = document.getElementById('checkout');
if (checkoutForm) {
checkoutForm.addEventListener('submit', async e => {
 e.preventDefault();
 const items = Object.values(cart);
 if (!items.length) {
  alert('Add products to your cart first.');
  return;
 }

 const f = new FormData(e.target);
 const phone = String(f.get('phone') || '').trim();
 const payload = {
  customer: f.get('customer'),
  phone: phone,
  address: f.get('address'),
  address_id: document.getElementById('saved-address-select')?.value || '',
  latitude: f.get('latitude'),
  longitude: f.get('longitude'),
  payment_method: f.get('payment_method') || 'COD',
  items: items.map(x => ({id: x.id, qty: x.qty}))
 };

 const result = document.getElementById('result');
 result.textContent = 'Submitting order…';

 try {
  const r = await fetch('/place-order', {
   method: 'POST',
   headers: {'Content-Type': 'application/json'},
   body: JSON.stringify(payload)
  });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || 'Could not place order');

  result.textContent = `Order #${d.order_id} saved. Total ₹${d.total.toFixed(2)}. Payment: ${d.payment_method}. Waiting for admin verification.`;

  Object.keys(cart).forEach(k => delete cart[k]);
  renderCart();

  if (d.upi_url) {
   const pay = document.createElement('a');
   pay.href = d.upi_url;
   pay.textContent = 'Pay ₹' + d.total.toFixed(2) + ' using UPI';
   pay.className = 'wa-button';
   result.appendChild(document.createElement('br'));
   result.appendChild(pay);
  }

  if (d.whatsapp_url) {
   const a = document.createElement('a');
   a.href = d.whatsapp_url;
   a.target = '_blank';
   a.rel = 'noopener';
   a.textContent = 'Send order to Vajra on WhatsApp';
   a.className = 'wa-button';
   result.appendChild(document.createElement('br'));
   result.appendChild(a);
  }

  if (paymentCheckTimer) clearInterval(paymentCheckTimer);
  await checkPaymentStatus(d.order_id, phone, result);
  paymentCheckTimer = setInterval(
   () => checkPaymentStatus(d.order_id, phone, result),
   5000
  );

 } catch (err) {
  result.textContent = err.message;
 }
});
}

let trackingTimer = null;
let trackingCredentials = null;
let trackingBusy = false;

async function refreshOrderTracking() {
 if (!trackingCredentials || trackingBusy) return;
 trackingBusy = true;

 const result = document.getElementById('tracking-result');

 try {
  const response = await fetch('/order-payment-status', {
   method: 'POST',
   headers: {'Content-Type': 'application/json'},
   body: JSON.stringify(trackingCredentials)
  });

  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Order not found.');

  result.replaceChildren();

  const details = [
   `Order #${data.order_id}`,
   `Customer: ${data.customer}`,
   `Total: ₹${data.total.toFixed(2)}`,
   `Payment method: ${data.payment_method}`,
   `Payment status: ${data.payment_status}`,
   `Delivery status: ${data.status}`,
   `Order date: ${data.created_at}`
  ];

  details.forEach(line => {
   const p = document.createElement('p');
   p.textContent = line;
   result.appendChild(p);
  });

  const heading = document.createElement('h3');
  heading.textContent = 'Delivery progress';
  result.appendChild(heading);

  const stages = [
   'New',
   'Accepted',
   'Preparing',
   'Out for delivery',
   'Delivered'
  ];

  if (data.status === 'Cancelled') {
   const cancelled = document.createElement('p');
   cancelled.textContent = '❌ This order has been cancelled.';
   result.appendChild(cancelled);
  } else {
   const current = stages.indexOf(data.status);

   stages.forEach((stage, index) => {
    const item = document.createElement('p');
    if (index < current) {
     item.textContent = '✅ ' + stage;
    } else if (index === current) {
     item.textContent = '🔵 ' + stage + ' — Current status';
    } else {
     item.textContent = '⚪ ' + stage;
    }
    result.appendChild(item);
   });
  }

  const message = document.createElement('h3');

  if (data.status === 'Delivered') {
   message.textContent = 'Your order has been delivered. Thank you for shopping with Vajra!';
  } else if (data.status === 'Cancelled') {
   message.textContent = 'Please contact Vajra Super Market if you need help with this order.';
  } else if (data.payment_method === 'COD') {
   message.textContent = 'Cash on Delivery selected. Please pay the delivery partner when your order arrives.';
  } else if (data.payment_status === 'Paid') {
   message.textContent = 'Payment received! Your delivery partner will reach you within 15 minutes.';
  } else {
   message.textContent = 'Payment verification is pending. Please wait for the shop to verify your payment.';
  }

  result.appendChild(message);

 } catch (error) {
  result.textContent = error.message;
 } finally {
  trackingBusy = false;
 }
}

const guestTrackForm = document.getElementById('track-form');

if (guestTrackForm) {
guestTrackForm.addEventListener('submit', async e => {
 e.preventDefault();

 const form = new FormData(e.target);
 trackingCredentials = {
  order_id: form.get('order_id'),
  phone: String(form.get('phone') || '').trim()
 };

 if (trackingTimer) clearInterval(trackingTimer);

 document.getElementById('tracking-result').textContent = 'Checking your order...';

 await refreshOrderTracking();

 trackingTimer = setInterval(refreshOrderTracking, 5000);
});
}


// VAJRA FLOATING ACTIVE ORDER TRACKER
(function () {
 const banner = document.getElementById('customer-order-banner');
 const list = document.getElementById('customer-orders-list');
 const toggle = document.getElementById('order-tracker-toggle');
 const title = document.getElementById('tracker-title');
 const subtitle = document.getElementById('tracker-subtitle');
 const arrow = document.getElementById('tracker-arrow');

 if (!banner || !list || !toggle) return;

 let busy = false;

 const steps = ['New', 'Accepted', 'Preparing', 'Out for delivery', 'Delivered'];

 function addText(parent, tag, value, className) {
  const el = document.createElement(tag);
  el.textContent = value || '';
  if (className) el.className = className;
  parent.appendChild(el);
  return el;
 }

 function renderOrder(order) {
  list.replaceChildren();

  const progress = document.createElement('div');
  progress.className = 'tracker-progress';

  const current = steps.indexOf(order.status);
  steps.slice(0, 4).forEach((step, index) => {
   const item = document.createElement('div');
   item.className = 'tracker-step' + (current >= index ? ' completed' : '');
   addText(item, 'span', '●');
   addText(item, 'small', step);
   progress.appendChild(item);
  });
  list.appendChild(progress);

  addText(list, 'h3', 'Order #' + order.id);
  addText(list, 'p', 'Status: ' + order.status);
  addText(list, 'p', 'Customer: ' + order.customer);
  addText(list, 'p', 'Items: ' + (order.items || 'Order details unavailable'));
  addText(list, 'p', 'Total: ₹' + Number(order.total).toFixed(2));
  addText(list, 'p', 'Payment: ' + order.payment_method + ' — ' + order.payment_status);
  addText(list, 'p', 'Delivery address: ' + (order.address || 'Not available'));
  addText(list, 'p', 'Order date: ' + (order.created_at || ''));

  if (order.latitude != null && order.longitude != null) {
   const map = document.createElement('a');
   map.href = 'https://www.google.com/maps?q=' +
     encodeURIComponent(order.latitude + ',' + order.longitude);
   map.target = '_blank';
   map.rel = 'noopener';
   map.textContent = '📍 View delivery location';
   list.appendChild(map);
  }

  const support = document.createElement('a');
  support.href = '/customer/my-orders';
  support.textContent = 'View My Orders';
  support.className = 'tracker-orders-link';
  list.appendChild(support);
 }

 toggle.addEventListener('click', () => {
  const opening = list.hidden;
  list.hidden = !opening;
  toggle.setAttribute('aria-expanded', String(opening));
  arrow.textContent = opening ? '⌄' : '⌃';
 });

 async function loadCustomerOrders() {
  if (busy) return;
  busy = true;

  try {
   const response = await fetch('/customer/orders', {cache: 'no-store'});
   if (response.status === 401) {
    banner.hidden = true;
    return;
   }

   const data = await response.json();
   if (!response.ok) throw new Error(data.error || 'Could not load orders.');

   const activeOrders = (data.orders || []).filter(order =>
    ['New', 'Accepted', 'Preparing', 'Out for delivery'].includes(order.status)
   );

   if (!activeOrders.length) {
    banner.hidden = true;
    list.hidden = true;
    return;
   }

   const order = activeOrders[0];
   banner.hidden = false;
   title.textContent = 'Track Order #' + order.id;
   subtitle.textContent = order.status + ' · ₹' + Number(order.total).toFixed(2);
   renderOrder(order);
  } catch (error) {
   console.log('Order tracker will retry.');
  } finally {
   busy = false;
  }
 }

 loadCustomerOrders();
 setInterval(loadCustomerOrders, 5000);
})();
