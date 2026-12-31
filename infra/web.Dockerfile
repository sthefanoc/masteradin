FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY apps/web/package*.json .
RUN test "$(node -v)" = v24.24.0 && test "$(npm -v)" = 11.21.3 && npm ci --no-audit
COPY apps/web .
RUN npm run build && chown -R node .next
USER node
CMD ["npm","start"]
