# Frontend - Vite React SPA -> Nginx
# Build context: ./frontend
# docker build -t scraping-frontend ./frontend
FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# VITE_API_URL injetado no build (ex: http://localhost:8000 ou https://api.seudominio.com)
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=$VITE_API_URL

RUN npm run build

# Runtime: Nginx serve dist estático (SPA)
FROM nginx:1.27-alpine

# curl para healthcheck (wget também existe, mas curl é usado no compose)
RUN apk add --no-cache curl

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
