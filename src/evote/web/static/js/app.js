// interacción de la interfaz: tema, copiar, chips, confirmaciones, toasts y animaciones
// no contiene lógica criptográfica, todo cifrado y firma ocurre en el servidor
(function () {
  "use strict";

  var reducirMovimiento = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // toasts accesibles que se cierran solos
  function toast(texto, tipo) {
    var cont = document.getElementById("toasts");
    if (!cont) { return; }
    var el = document.createElement("div");
    el.className = "toast " + (tipo || "info");
    el.textContent = texto;
    cont.appendChild(el);
    setTimeout(function () { el.classList.add("saliendo"); }, 3200);
    setTimeout(function () { el.remove(); }, 3600);
  }

  // alternar tema claro y oscuro y recordarlo
  function iniciarTema() {
    var boton = document.getElementById("tema-boton");
    if (!boton) { return; }
    boton.addEventListener("click", function () {
      var actual = document.documentElement.getAttribute("data-theme");
      var nuevo = actual === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", nuevo);
      try { localStorage.setItem("evote-tema", nuevo); } catch (e) {}
    });
  }

  // copiar al portapapeles con respaldo para navegadores sin api moderna
  function copiar(texto) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(texto);
    }
    return new Promise(function (resolve, reject) {
      var area = document.createElement("textarea");
      area.value = texto;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = document.execCommand("copy");
      area.remove();
      ok ? resolve() : reject();
    });
  }

  // botones de los chips, copiar y ver completo
  function iniciarChips() {
    document.addEventListener("click", function (ev) {
      var boton = ev.target.closest(".chip-boton");
      if (!boton) { return; }
      var chip = boton.closest(".chip");
      if (boton.dataset.accion === "copiar") {
        copiar(chip.dataset.full).then(
          function () { toast("Copiado al portapapeles", "ok"); },
          function () { toast("No se pudo copiar", "error"); }
        );
      } else {
        var texto = chip.querySelector(".chip-texto");
        var expandido = chip.classList.toggle("expandido");
        texto.textContent = expandido ? texto.dataset.largo : texto.dataset.corto;
        boton.textContent = expandido ? "−" : "···";
      }
    });
  }

  // confirmación antes de enviar formularios delicados y estado ocupado en botones
  function iniciarFormularios() {
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
      form.addEventListener("submit", function (ev) {
        if (!window.confirm(form.dataset.confirm)) { ev.preventDefault(); }
      });
    });
    document.querySelectorAll("form").forEach(function (form) {
      form.addEventListener("submit", function (ev) {
        if (ev.defaultPrevented || form.hasAttribute("data-form")) { return; }
        var boton = form.querySelector("button[data-ocupado]");
        if (boton) {
          boton.dataset.original = boton.textContent;
          boton.textContent = boton.dataset.ocupado;
          setTimeout(function () { boton.disabled = true; }, 0);
        }
      });
    });
  }

  // animación de sellado, las celdas pasan de 0 o 1 a su inicio hexadecimal
  function iniciarSellado() {
    document.querySelectorAll("[data-sellado]").forEach(function (el, i) {
      var chip = el.parentElement.querySelector(".chip");
      if (!chip) { return; }
      var hex = chip.dataset.full.slice(0, 12);
      if (reducirMovimiento) { el.textContent = hex; el.classList.add("sellado-listo"); return; }
      setTimeout(function () {
        el.classList.add("sellando");
        setTimeout(function () { el.textContent = hex + "…"; el.classList.remove("sellando"); el.classList.add("sellado-listo"); }, 450);
      }, 500 + i * 300);
    });
  }

  // las barras de resultados crecen desde cero hasta su porcentaje
  function iniciarBarras() {
    var barras = document.querySelectorAll(".barra-relleno");
    barras.forEach(function (b) { b.style.width = reducirMovimiento ? b.dataset.pct + "%" : "0%"; });
    if (reducirMovimiento) { return; }
    requestAnimationFrame(function () {
      requestAnimationFrame(function () { barras.forEach(function (b) { b.style.width = b.dataset.pct + "%"; }); });
    });
  }

  // los pasos del escrutinio aparecen uno tras otro
  function iniciarPasos() {
    var pasos = document.querySelectorAll("[data-pasos] .paso");
    pasos.forEach(function (p, i) {
      if (reducirMovimiento) { return; }
      p.classList.add("oculto");
      setTimeout(function () { p.classList.remove("oculto"); }, 400 + i * 900);
    });
  }

  // contador que sube hasta el número de papeletas
  function iniciarContadores() {
    document.querySelectorAll("[data-contador]").forEach(function (el) {
      var meta = parseInt(el.dataset.contador, 10) || 0;
      if (reducirMovimiento || meta === 0) { return; }
      var actual = 0;
      var paso = Math.max(1, Math.ceil(meta / 25));
      var reloj = setInterval(function () {
        actual = Math.min(meta, actual + paso);
        el.textContent = actual;
        if (actual >= meta) { clearInterval(reloj); }
      }, 30);
    });
  }

  // toasts a partir de mensajes del servidor
  function iniciarMensajes() {
    document.querySelectorAll("[data-toast]").forEach(function (el) {
      toast(el.dataset.toast, el.classList.contains("alerta-error") ? "error" : "ok");
    });
  }

  // laboratorio, llama a las apis json y pinta el resultado con textContent
  function filaLab(titulo, valor, clase) {
    var fila = document.createElement("div");
    fila.className = "lab-fila " + (clase || "");
    var t = document.createElement("span");
    t.className = "lab-titulo";
    t.textContent = titulo;
    var v = document.createElement("code");
    v.className = "lab-valor";
    v.textContent = valor;
    fila.appendChild(t);
    fila.appendChild(v);
    return fila;
  }

  function corto(hex) {
    return hex.length > 28 ? hex.slice(0, 12) + "…" + hex.slice(-12) : hex;
  }

  function llamarApi(ruta, datos) {
    var token = document.querySelector('meta[name="csrf-token"]').content;
    return fetch(ruta, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": token },
      body: JSON.stringify(datos),
      credentials: "same-origin"
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, datos: j }; }); });
  }

  function pintarPaillier(salida, d) {
    salida.replaceChildren(
      filaLab("Enc(" + d.a + ")", corto(d.cifrado_a)),
      filaLab("Enc(" + d.b + ")", corto(d.cifrado_b)),
      filaLab("Enc(a) × Enc(b) mod n²", corto(d.producto)),
      filaLab("Dec del producto", String(d.descifrado), d.coincide ? "ok" : "mal"),
      filaLab("a + b", String(d.suma), d.coincide ? "ok" : "mal")
    );
  }

  function pintarRsa(salida, d) {
    salida.replaceChildren(
      filaLab("Firma RSA", corto(d.firma)),
      filaLab("Bit volteado", String(d.bit)),
      filaLab("Mensaje original", d.verifica_original ? "firma válida" : "firma inválida", d.verifica_original ? "ok" : "mal"),
      filaLab("Mensaje con 1 bit alterado", d.verifica_alterado ? "firma válida" : "firma inválida", d.verifica_alterado ? "mal" : "ok")
    );
  }

  function iniciarLab() {
    document.querySelectorAll("form[data-form]").forEach(function (form) {
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var tipo = form.dataset.form;
        var salida = document.querySelector('[data-salida="' + tipo + '"]');
        var boton = form.querySelector("button");
        var original = boton.textContent;
        boton.textContent = boton.dataset.ocupado;
        boton.disabled = true;
        // esqueleto de carga mientras responde el servidor
        salida.innerHTML = '<div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>';
        var datos = tipo === "paillier"
          ? { a: document.getElementById("num-a").value, b: document.getElementById("num-b").value }
          : { mensaje: document.getElementById("mensaje").value, bit: document.getElementById("bit").value };
        llamarApi("/api/lab/" + tipo, datos).then(function (res) {
          if (!res.ok) { salida.textContent = ""; toast(res.datos.error || "Error en el laboratorio", "error"); return; }
          if (tipo === "paillier") { pintarPaillier(salida, res.datos); } else { pintarRsa(salida, res.datos); }
        }).catch(function () {
          salida.textContent = "";
          toast("No se pudo conectar con el servidor", "error");
        }).finally(function () {
          boton.textContent = original;
          boton.disabled = false;
        });
      });
    });
  }

  function iniciarCandidatos() {
    var lista = document.getElementById("lista-candidatos");
    var botonAgregar = document.getElementById("agregar-candidato");
    if (!lista || !botonAgregar) { return; }

    function actualizarEstado() {
      var filas = lista.querySelectorAll(".candidato-fila");
      filas.forEach(function (fila, idx) {
        var input = fila.querySelector('input[name="candidato_nombre"]');
        if (input) { input.placeholder = "Nombre del candidato " + (idx + 1); }
        var quitar = fila.querySelector("[data-quitar-candidato]");
        if (quitar) { quitar.disabled = filas.length <= 2; }
      });
    }

    botonAgregar.addEventListener("click", function () {
      var fila = document.createElement("div");
      fila.className = "candidato-fila";
      fila.innerHTML =
        '<input type="text" name="candidato_nombre" maxlength="80" placeholder="Nombre del candidato" required>' +
        '<input type="file" name="candidato_foto" accept="image/png,image/jpeg,image/webp" aria-label="Foto del candidato">' +
        '<button type="button" class="boton boton-fantasma boton-chico" data-quitar-candidato>Quitar</button>';
      lista.appendChild(fila);
      actualizarEstado();
    });

    lista.addEventListener("click", function (ev) {
      var quitar = ev.target.closest("[data-quitar-candidato]");
      if (!quitar || lista.querySelectorAll(".candidato-fila").length <= 2) { return; }
      quitar.closest(".candidato-fila").remove();
      actualizarEstado();
    });

    actualizarEstado();
  }

  function iniciarAccesoDemo() {
    document.addEventListener("click", function (ev) {
      var boton = ev.target.closest("[data-demo-usuario]");
      if (!boton) { return; }
      var form = document.querySelector('form[action="/login"]');
      var campoUsuario = document.getElementById("usuario");
      var campoClave = document.getElementById("clave");
      if (!form || !campoUsuario || !campoClave) { return; }
      campoUsuario.value = boton.dataset.demoUsuario;
      campoClave.value = boton.dataset.demoClave;
      if (form.requestSubmit) { form.requestSubmit(); } else { form.submit(); }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    iniciarTema();
    iniciarChips();
    iniciarFormularios();
    iniciarCandidatos();
    iniciarAccesoDemo();
    iniciarSellado();
    iniciarBarras();
    iniciarPasos();
    iniciarContadores();
    iniciarMensajes();
    iniciarLab();
  });
})();
