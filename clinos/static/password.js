const toggle = document.getElementById("reveal");
const field = document.getElementById("id_password");
toggle.hidden = false;
toggle.addEventListener("click", () => {
  field.type = field.type === "password" ? "text" : "password";
  toggle.setAttribute("aria-pressed", String(field.type === "text"));
});
