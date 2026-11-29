FROM node:22-bookworm-slim
WORKDIR /app
# git: one of Baileys' dependencies installs from a git URL
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY package.json package-lock.json* ./
RUN npm install --omit=dev --no-audit --no-fund
COPY src ./src
ENV NODE_ENV=production AUTH_DIR=/data/auth
VOLUME /data
EXPOSE 3100
CMD ["npx", "tsx", "src/index.ts"]
