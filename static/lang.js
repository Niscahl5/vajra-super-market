
const translations = {
 en: {
  delivery: "DELIVERING TO",
  location: "Your location",
  login: "Login",
  eyebrow: "YOUR NEIGHBOURHOOD GROCERY STORE",
  headline: "Groceries delivered<br><span>to your doorstep.</span>",
  welcome: "Fresh essentials, everyday value.",
  deals: "VAJRA DAILY DEALS",
  promo: "Everyday essentials<br>at great prices!",
  favourites: "Shop your daily favourites",
  looking: "What are you looking for?",
  explore: "Explore our grocery collection",
  search: "🔍 Search for rice, milk, fruits...",
  categories: "All categories",
  popular: "Popular products",
  picks: "Fresh picks for you",
  empty: "Your cart is empty.",
  cart: "🛒 Your cart",
  total: "Total:",
  details: "Delivery details",
  customer: "Your name",
  phone: "Mobile number",
  address: "Full delivery address",
  order: "Place order →",
  home: "Home",
  categoryNav: "Categories",
  cartNav: "Cart",
  footer: "© Vajra Super Market · Freshness at your doorstep"
 },
 kn: {
  delivery: "ವಿತರಣೆ ಸ್ಥಳ",
  location: "ನಿಮ್ಮ ಸ್ಥಳ",
  login: "ಲಾಗಿನ್",
  eyebrow: "ನಿಮ್ಮ ಹತ್ತಿರದ ದಿನಸಿ ಅಂಗಡಿ",
  headline: "ದಿನಸಿ ಸಾಮಗ್ರಿಗಳು<br><span>ನಿಮ್ಮ ಮನೆ ಬಾಗಿಲಿಗೆ.</span>",
  welcome: "ತಾಜಾ ಅಗತ್ಯ ವಸ್ತುಗಳು, ಪ್ರತಿದಿನ ಉತ್ತಮ ಬೆಲೆ.",
  deals: "ವಜ್ರಾ ದೈನಂದಿನ ಕೊಡುಗೆಗಳು",
  promo: "ಪ್ರತಿದಿನದ ಅಗತ್ಯ ವಸ್ತುಗಳು<br>ಉತ್ತಮ ಬೆಲೆಯಲ್ಲಿ!",
  favourites: "ನಿಮ್ಮ ಮೆಚ್ಚಿನ ವಸ್ತುಗಳನ್ನು ಖರೀದಿಸಿ",
  looking: "ನಿಮಗೆ ಏನು ಬೇಕು?",
  explore: "ನಮ್ಮ ದಿನಸಿ ಉತ್ಪನ್ನಗಳನ್ನು ನೋಡಿ",
  search: "🔍 ಅಕ್ಕಿ, ಹಾಲು, ಹಣ್ಣುಗಳನ್ನು ಹುಡುಕಿ...",
  categories: "ಎಲ್ಲಾ ವಿಭಾಗಗಳು",
  popular: "ಜನಪ್ರಿಯ ಉತ್ಪನ್ನಗಳು",
  picks: "ನಿಮಗಾಗಿ ತಾಜಾ ಆಯ್ಕೆಗಳು",
  empty: "ನಿಮ್ಮ ಕಾರ್ಟ್ ಖಾಲಿಯಾಗಿದೆ.",
  cart: "🛒 ನಿಮ್ಮ ಕಾರ್ಟ್",
  total: "ಒಟ್ಟು:",
  details: "ವಿತರಣೆಯ ವಿವರಗಳು",
  customer: "ನಿಮ್ಮ ಹೆಸರು",
  phone: "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ",
  address: "ಪೂರ್ಣ ವಿಳಾಸ",
  order: "ಆರ್ಡರ್ ಮಾಡಿ →",
  home: "ಮುಖಪುಟ",
  categoryNav: "ವಿಭಾಗಗಳು",
  cartNav: "ಕಾರ್ಟ್",
  footer: "© ವಜ್ರಾ ಸೂಪರ್ ಮಾರ್ಕೆಟ್ · ತಾಜಾತನ ನಿಮ್ಮ ಮನೆ ಬಾಗಿಲಿಗೆ"
 }
};

function setLanguage(lang) {
 const t = translations[lang] || translations.en;
 document.querySelector(".delivery-info small").textContent = t.delivery;
 document.querySelector(".delivery-info strong").innerHTML = t.location + " <span>⌄</span>";
 document.querySelector(".admin-link").textContent = t.login;
 document.querySelector(".eyebrow").textContent = t.eyebrow;
 document.querySelector(".welcome h1").innerHTML = t.headline;
 document.querySelector(".welcome > p:last-child").textContent = t.welcome;
 document.querySelector(".promo-tag").textContent = t.deals;
 document.querySelector(".promo-banner h2").innerHTML = t.promo;
 document.querySelector(".promo-banner p").textContent = t.favourites;
 document.querySelector(".shop-heading h2").textContent = t.looking;
 document.querySelector(".shop-heading p").textContent = t.explore;
 document.querySelector("#search").placeholder = t.search;
 document.querySelector("#category option[value='']").textContent = t.categories;
 document.querySelector(".section-title h2").textContent = t.popular;
 document.querySelector(".section-title span").textContent = t.picks;
 document.querySelector(".cart-panel h2").innerHTML = t.cart + ' <span id="cart-count">' + document.getElementById("cart-count").textContent + '</span>';
 document.querySelector(".cart-panel h3").childNodes[0].textContent = t.total + " ";
 document.querySelector(".delivery-panel h2").textContent = t.details;
 document.querySelector('[name="customer"]').placeholder = t.customer;
 document.querySelector('[name="phone"]').placeholder = t.phone;
 document.querySelector('[name="address"]').placeholder = t.address;
 document.querySelector('#checkout button[type="submit"]').textContent = t.order;
 const nav = document.querySelectorAll(".bottom-nav a span");
 nav[0].textContent = t.home;
 nav[1].textContent = t.categoryNav;
 nav[2].textContent = t.cartNav;
 document.querySelector("footer").textContent = t.footer;
 document.documentElement.lang = lang;
 localStorage.setItem("vajra-language", lang);
}

window.addEventListener("DOMContentLoaded", () => {
 setLanguage(localStorage.getItem("vajra-language") || "en");
});
