FROM nginxinc/nginx-unprivileged:1.27-alpine

# L'immagine gira già con utente non-root (nginx, UID 101) sulla porta 8080
COPY --chown=101:101 nginx.conf /etc/nginx/conf.d/default.conf
COPY --chown=101:101 index.html styles.css script.js theme-init.js /usr/share/nginx/html/

EXPOSE 8080

HEALTHCHECK --interval=20s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:8080/api/health || exit 1
