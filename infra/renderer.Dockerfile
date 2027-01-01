FROM mcr.microsoft.com/playwright:v1.66.1-noble@sha256:6e51ecafc37cbc4a35e851b5610767561f89e7f0de7d2e91032b74a24f854199
WORKDIR /test
COPY packages/crawler/lab/package*.json .
RUN npm ci --ignore-scripts --no-audit && npx playwright --version | grep '1.66.1'
RUN ln -s /ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell /test/lab-browser && test -x /test/lab-browser
RUN mkdir /run/render && chown pwuser /run/render
COPY packages/crawler/renderer.mjs .
USER pwuser
CMD ["node", "renderer.mjs"]
