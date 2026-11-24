# Frontend - Vite React SPA -> Nginx
# Build context: ./frontend
# docker build -t scraping-frontend ./frontend
FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

ARG VITE_API_URL=http://localhost:8001
ENV VITE_API_URL=$VITE_API_URL
ARG VITE_FRONTEND_URL=http://localhost:5173
ENV VITE_FRONTEND_URL=$VITE_FRONTEND_URL
# Umami (analytics de tráfego) — vazio desativa o tracking
ARG VITE_UMAMI_WEBSITE_ID=
ENV VITE_UMAMI_WEBSITE_ID=$VITE_UMAMI_WEBSITE_ID
ARG VITE_UMAMI_SCRIPT_URL=https://cloud.umami.is/script.js
ENV VITE_UMAMI_SCRIPT_URL=$VITE_UMAMI_SCRIPT_URL
ARG VITE_UMAMI_DOMAINS=
ENV VITE_UMAMI_DOMAINS=$VITE_UMAMI_DOMAINS

RUN npm run build

# Runtime: Nginx serve dist estático (SPA)
FROM nginx:1.27-alpine

# curl para healthcheck (wget também existe, mas curl é usado no compose)
RUN apk add --no-cache curl

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
