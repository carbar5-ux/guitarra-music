// Service worker mínimo: permite instalar Guitarra Music como app en el celular.
// No guarda nada en caché: la app siempre necesita el servidor para analizar canciones.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
