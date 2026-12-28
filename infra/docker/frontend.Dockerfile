# Build from the repository root:
#   docker build -f infra/docker/frontend.Dockerfile -t securebox-web .
FROM oven/bun:1.2-alpine AS deps
WORKDIR /app
COPY apps/frontend/package.json apps/frontend/bun.lock ./
RUN bun install --frozen-lockfile

# Bun installs the packages, Node builds them: the Next.js build crashes when Bun runs it.
FROM node:22-alpine AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_OUTPUT=standalone
COPY --from=deps /app/node_modules ./node_modules
COPY apps/frontend/ ./
RUN node node_modules/next/dist/bin/next build

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0 \
    SECUREBOX_API_URL=http://api:8000

RUN addgroup -S -g 1001 nodejs && adduser -S -u 1001 -G nodejs nextjs

COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --start-interval=1s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:3000/icon.svg

CMD ["node", "server.js"]
