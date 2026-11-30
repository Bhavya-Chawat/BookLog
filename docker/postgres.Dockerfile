# PostgreSQL that fills itself with the BookLog catalogue the first time it starts
FROM python:3.12-slim AS unzip
COPY database/booklog-database.zip /tmp/
RUN python -m zipfile -e /tmp/booklog-database.zip /tmp/out

FROM postgres:18
COPY --from=unzip /tmp/out/booklog.dump /booklog/booklog.dump
COPY backend/db/migrations/ /booklog/migrations/
COPY docker/init-db.sh /docker-entrypoint-initdb.d/10-booklog.sh
RUN sed -i 's/\r$//' /docker-entrypoint-initdb.d/10-booklog.sh
