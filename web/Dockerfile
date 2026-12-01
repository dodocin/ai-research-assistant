# syntax=docker/dockerfile:1
#
# The web image. Builds the Next app, then ships only Next's "standalone"
# output — a self-contained server plus static assets — in a slim runner.

FROM node:22-slim AS builder
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# NEXT_PUBLIC_* values are inlined into the client bundle at BUILD time, so the
# API base must be known here. Overridden per environment via a build arg
# (e.g. the deployed API URL on Railway).
ARG NEXT_PUBLIC_API_BASE=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE=$NEXT_PUBLIC_API_BASE

RUN npm run build

FROM node:22-slim AS runner
WORKDIR /app
ENV NODE_ENV=production \
    PORT=3000

# Standalone output: the traced server, its static assets, and public/ (which
# holds the react-pdf worker).
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

EXPOSE 3000
CMD ["node", "server.js"]
