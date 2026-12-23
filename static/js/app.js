// Small progressive enhancements. Every page still works without JavaScript.
(function () {
  "use strict";

  // Mobile menu
  var toggle = document.querySelector(".menu-toggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var open = toggle.closest(".sidebar").classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
  }

  // Ask before destructive actions: <form data-confirm="...">
  document.addEventListener("submit", function (event) {
    var message = event.target.getAttribute("data-confirm");
    if (message && !window.confirm(message)) {
      event.preventDefault();
    }
  });

  // Profile: the two new passwords must match.
  var password = document.getElementById("new_password");
  var repeat = document.getElementById("confirm_password");
  if (password && repeat) {
    var checkPassword = function () {
      repeat.setCustomValidity(password.value !== repeat.value ? "Passwords must match." : "");
    };
    password.addEventListener("input", checkPassword);
    repeat.addEventListener("input", checkPassword);
    checkPassword();
  }

  // Event form: end time must be after start time
  var start = document.getElementById("start_at");
  var end = document.getElementById("end_at");
  if (start && end) {
    var check = function () {
      var invalid = start.value && end.value && end.value <= start.value;
      end.setCustomValidity(invalid ? "End time must be after the start time." : "");
    };
    start.addEventListener("input", check);
    end.addEventListener("input", check);
    check();
  }
})();
