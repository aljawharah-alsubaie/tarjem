# Stage 1: install dependencies exactly as locked in package-lock.json
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# Stage 2: build. NEXT_PUBLIC_* values are baked into the JavaScript here.
FROM node:22-alpine AS builder
WORKDIR /app
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# Stage 3: run only the standalone output (no source, no dev dependencies)
FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S tarjem && adduser -S tarjem -G tarjem
COPY --from=builder --chown=tarjem:tarjem /app/.next/standalone ./
COPY --from=builder --chown=tarjem:tarjem /app/.next/static ./.next/static
USER tarjem
EXPOSE 3000
CMD ["node", "server.js"]
