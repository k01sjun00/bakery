#!/bin/sh
set -e

until psql $DATABASE_URL -c '\l'; do
  >&2 echo "Postgres is unavailable - sleeping"
  sleep 1
done

>&2 echo "Postgres is up - continuing"

# 컨테이너가 뜰 때마다 migrate 하지 않는다. 필요할 때만 DJANGO_MIGRATE=on 으로 켠다
# (여러 인스턴스가 동시에 migrate 하는 경합 방지). docker-compose 데모는 on 으로 둔다.
if [ "x$DJANGO_MIGRATE" = 'xon' ] && [ "$1" = '/venv/bin/uwsgi' ]; then
    /venv/bin/python manage.py migrate --noinput
fi

if [ "x$DJANGO_LOAD_INITIAL_DATA" = 'xon' ]; then
	/venv/bin/python manage.py load_initial_data
fi

exec "$@"
