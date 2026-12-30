# Mesma versão do servidor: o pg_dump não pode ser mais antigo que o banco.
FROM postgres:16-alpine
COPY copias.sh /usr/local/bin/copias
RUN chmod 755 /usr/local/bin/copias
ENTRYPOINT ["copias"]
