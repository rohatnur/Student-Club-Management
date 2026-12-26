/*
 * Client-side form feedback (FE-04).
 * Uses the HTML5 constraint attributes Django already renders (required,
 * maxlength, minlength, min, max, type) and shows a readable message under
 * the field. The server and the data layer check everything again.
 */
(function () {
  "use strict";

  function labelText(el) {
    var label = el.id ? el.form.querySelector('label[for="' + CSS.escape(el.id) + '"]') : null;
    var text = label ? label.textContent : (el.getAttribute('aria-label') || el.name.replace(/_/g, ' '));
    return text.replace("*", "").trim();
  }

  function messageFor(el) {
    var v = el.validity;
    var label = labelText(el);
    if (v.badInput) return el.type === "number" ? label + " must be a number." : "Enter a complete, valid value for " + label.toLowerCase() + ".";
    if (v.valueMissing) {
      return el.tagName === "SELECT" ? "Select a " + label.toLowerCase() + "." : label + " is required.";
    }
    if (v.typeMismatch && el.type === "email") return "Enter a valid email address, like name@example.com.";
    if (v.tooShort) return label + " must be at least " + el.minLength + " characters (now " + el.value.length + ").";
    if (v.tooLong) return label + " can be at most " + el.maxLength + " characters.";
    if (v.rangeUnderflow) return label + " must be at least " + el.min + ".";
    if (v.rangeOverflow) return label + " can be at most " + el.max + ".";
    if (v.stepMismatch) return label + " must be a whole number.";
    return el.validationMessage;
  }

  function errorBox(el) {
    var field = el.closest(".field");
    if (!field) return null;
    var box = field.querySelector(".field-error");
    if (!box) {
      box = document.createElement("p");
      box.className = "field-error";
      box.id = "err-" + (el.id || el.name);
      field.appendChild(box);
    }
    if (!box.id) box.id = "err-" + (el.id || el.name);
    return box;
  }

  function show(el) {
    var box = errorBox(el);
    if (!el.checkValidity()) {
      el.setAttribute("aria-invalid", "true");
      if (box) { box.textContent = messageFor(el); el.setAttribute("aria-describedby", box.id); }
      return false;
    }
    el.removeAttribute("aria-invalid");
    if (box) box.textContent = "";
    el.removeAttribute("aria-describedby");
    return true;
  }

  function fields(form) {
    return Array.prototype.filter.call(form.elements, function (el) {
      return el.name && el.willValidate && !el.disabled && el.type !== "hidden" && el.type !== "submit" && el.name !== "csrfmiddlewaretoken";
    });
  }

  document.querySelectorAll("form[data-validate]").forEach(function (form) {
    if (!form.querySelector(".field")) return;
    form.noValidate = true;
    form.addEventListener("submit", function (event) {
      var firstBad = null;
      fields(form).forEach(function (el) {
        if (!show(el) && !firstBad) firstBad = el;
      });
      if (firstBad) { event.preventDefault(); firstBad.focus(); }
    });
    // No validation on blur: a message appearing under the last field would push
    // the Submit button down between mouse-down and mouse-up and swallow the click.
    // Fields are checked on submit; once marked invalid they re-check while typing.
    fields(form).forEach(function (el) {
      el.addEventListener("input", function () { if (el.hasAttribute("aria-invalid")) show(el); });
      el.addEventListener("change", function () { if (el.hasAttribute("aria-invalid")) show(el); });
    });
  });

  // Confirmation before destructive actions (delete, withdraw, reject, cancel).
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm(form.getAttribute("data-confirm"))) event.preventDefault();
    });
  });

  // Week 3: one click, one request. A form marked data-once disables its buttons after the
  // first submit, so a double click cannot send Register or Create twice. This runs after the
  // checks above and does nothing when they stopped the submit. The buttons are disabled in a
  // timer, because a disabled button is left out of the posted data (for example status=cancelled).
  var submittedForms = new WeakMap();
  document.querySelectorAll("form[data-once]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (event.defaultPrevented) return;
      if (submittedForms.has(form)) {
        event.preventDefault();
        return;
      }
      // Lock immediately, even for a second submit before the timer runs.
      var enabledButtons = Array.from(form.querySelectorAll("button[type=submit], button:not([type])"))
        .filter(function (b) { return !b.disabled; });
      submittedForms.set(form, enabledButtons);
      window.setTimeout(function () {
        if (!submittedForms.has(form)) return;
        enabledButtons.forEach(function (b) { b.disabled = true; });
      }, 0);
    });
  });
  // Back button: the page can come back from the browser cache with disabled buttons.
  window.addEventListener("pageshow", function (event) {
    if (!event.persisted) return;
    document.querySelectorAll("form[data-once]").forEach(function (form) {
      if (!submittedForms.has(form)) return;
      submittedForms.get(form).forEach(function (b) { b.disabled = false; });
      submittedForms.delete(form);
    });
  });
})();
