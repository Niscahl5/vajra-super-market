const cart = {};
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
 renderCart();
}
function renderCart(){
 const items=Object.values(cart); document.getElementById('cart-count').textContent=items.reduce((s,x)=>s+x.qty,0);
 document.getElementById('cart-lines').innerHTML=items.length?items.map(x=>`<div class="cart-line"><span>${x.name} × ${x.qty}</span><span><button type="button" class="qty" onclick="changeQty(${x.id},-1)">−</button> <button type="button" class="qty" onclick="changeQty(${x.id},1)">+</button> ₹${(x.price*x.qty).toFixed(2)}</span></div>`).join(''):'Your cart is empty.';
 document.getElementById('total').textContent='₹'+items.reduce((s,x)=>s+x.price*x.qty,0).toFixed(2);
}
document.getElementById('search').addEventListener('input',filterProducts);
document.getElementById('category').addEventListener('change',filterProducts);
function filterProducts(){
 const q=document.getElementById('search').value.toLowerCase();
 const c=document.getElementById('category').value;
 document.querySelectorAll('.product').forEach(p=>{
  p.hidden=!(p.dataset.name.includes(q)&&(!c||p.dataset.category===c));
 });
 document.querySelectorAll('.category-chip').forEach(b=>{
  b.classList.toggle('active',b.dataset.categoryFilter===c);
 });
}
document.querySelectorAll('.category-chip').forEach(b=>{
 b.addEventListener('click',()=>{
  document.getElementById('category').value=b.dataset.categoryFilter;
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

document.getElementById('checkout').addEventListener('submit', async e => {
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


// VAJRA AUTOMATIC CUSTOMER ORDER TRACKING
(function () {
 const banner = document.getElementById('customer-order-banner');
 const list = document.getElementById('customer-orders-list');
 if (!banner || !list) return;

 let busy = false;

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

   list.replaceChildren();

   if (!data.orders.length) {
    banner.hidden = true;
    return;
   }

   banner.hidden = false;

   data.orders.slice(0, 5).forEach(order => {
    const card = document.createElement('div');
    card.className = 'customer-order-card';

    const heading = document.createElement('h3');
    heading.textContent = 'Order #' + order.id + ' — ' + order.status;

    const total = document.createElement('p');
    total.textContent = 'Total: ₹' + Number(order.total).toFixed(2);

    const payment = document.createElement('p');
    payment.textContent = 'Payment: ' + order.payment_method +
      ' — ' + order.payment_status;

    const date = document.createElement('p');
    date.textContent = 'Order date: ' + order.created_at;

    card.append(heading, total, payment, date);
    list.appendChild(card);
   });
  } catch (error) {
   console.log('Customer order updates will retry.');
  } finally {
   busy = false;
  }
 }

 loadCustomerOrders();
 setInterval(loadCustomerOrders, 5000);
})();
