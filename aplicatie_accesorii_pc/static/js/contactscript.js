const f = document.getElementById("contact");
f.tip_mesaj.onchange = function () {
    const optiuni = document.getElementById("departamente-" + this.value);
    f.departament.innerHTML = optiuni ? optiuni.innerHTML : '<option value="">Neselectat</option>';
};
function actualizeaza() {
    document.getElementById("contor").textContent = f.cnp.value.replace(/[^0-9]/g, "").length + " / 13 cifre";
    document.getElementById("trimite").disabled = !f.acord_gdpr.checked;
    if (!f.imagine1.files.length) f.imagine2.value = "";
    if (!f.imagine2.files.length) f.imagine3.value = "";
    document.getElementById("imagine2").hidden = !f.imagine1.files.length;
    document.getElementById("imagine3").hidden = !f.imagine2.files.length;
    document.getElementById("maxim").hidden = !f.imagine3.files.length;
}
f.oninput = actualizeaza;
f.onchange = actualizeaza;
f.onreset = () => setTimeout(actualizeaza, 0);
actualizeaza();
