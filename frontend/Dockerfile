FROM node:22-bookworm-slim AS build

WORKDIR /app

ENV CI=false
ENV GENERATE_SOURCEMAP=false

COPY package.json ./

RUN yarn install --network-timeout 300000

COPY . .

ARG REACT_APP_BACKEND_URL=
ENV REACT_APP_BACKEND_URL=$REACT_APP_BACKEND_URL

RUN yarn build

FROM nginx:1.27-alpine

COPY --from=build /app/build /usr/share/nginx/html

COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
