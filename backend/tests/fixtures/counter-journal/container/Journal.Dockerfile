FROM node:22-alpine
WORKDIR /opt/journal
COPY server.mjs .
RUN mkdir -p /var/journal/entries && chown 10021:10021 /var/journal/entries
ENV JOURNAL_PORT=7419 JOURNAL_DATA_DIR=/var/journal/entries
USER 10021:10021
EXPOSE 7419/tcp
CMD ["node", "server.mjs"]
