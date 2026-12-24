# DRS – Tim 16 | Planinarske staze

## Opis projekta

Platforma za razmenu planinarskih staza i uspona.

Projekat se razvija u okviru predmeta Distribuirani računarski
sistemi na Fakultetu tehničkih nauka.

- Školska godina: 2026/2027
- Tim: 16
- Tema: Platforma za razmenu planinarskih staza i uspona

Za KT1 su dostupni registracija, prijava, odjava i kontrola pristupa.
Za prvi start pratite [pokretanje projekta](#pokretanje-projekta).
Za integraciju novih modula pogledajte [Flask dekoratore](#upotreba-u-ostalim-modulima)
i [React rute i API klijent](#api-i-rute-za-tim).

## Tehnologije

### Frontend
- React
- TypeScript
- Vite
- Axios
- React Router
- Socket.IO Client
- ESLint

### Backend
- Python 3.12
- Flask
- Flask-SQLAlchemy
- Flask-Migrate
- Flask-JWT-Extended
- Flask-CORS
- Flask-SocketIO
- Pytest

### Infrastruktura
- PostgreSQL 17
- Redis 7
- Docker
- Docker Compose
- Git i GitHub

## Arhitektura sistema

Lokalno okruženje koristi šest servisa.

1. Client – korisnički interfejs.
2. Engine – obrada zahteva i poslovna logika.
3. Database – PostgreSQL baza za trajno čuvanje podataka.
4. Redis – keš baza i pomoćni bezbednosni podaci.
5. Email worker – obrada poruka iz baze i slanje preko SMTP-a.
6. Mailpit – lokalni SMTP server sa veb prikazom poruka.

Client komunicira sa Engine servisom putem REST API-ja
i WebSocket komunikacije.

Engine pristupa PostgreSQL i Redis bazama.

Svaki servis se pokreće u zasebnom Docker kontejneru.

```mermaid
flowchart LR
    Client["Client - React"]
    Engine["Engine - Flask"]
    Database["PostgreSQL"]
    Redis["Redis"]

    Client <-->|REST API / WebSocket| Engine
    Engine <-->|SQLAlchemy / CRUD| Database
    Engine <-->|Cache| Redis
    Worker["Email worker"] <-->|Red poruka| Database
    Worker -->|SMTP| Mailpit
```

## Struktura projekta

```text
DRS_tim16/
├── client/
│   ├── src/
│   │   ├── api/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── routes/
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── context/
│   │   ├── types/
│   │   ├── services/
│   │   └── utils/
│   ├── .env.example
│   ├── .dockerignore
│   ├── Dockerfile
│   └── package.json
│
├── engine/
│   ├── app/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── middleware/
│   │   ├── workers/
│   │   ├── utils/
│   │   ├── cli.py
│   │   ├── config.py
│   │   ├── extensions.py
│   │   └── __init__.py
│   ├── migrations/
│   ├── tests/
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── requirements.txt
│   └── run.py
│
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Pokretanje projekta

### 1. Preduslovi

Za pokretanje kompletnog sistema potrebno je imati
instalirane:

- Git
- Docker Desktop (ili Docker Engine)
- Docker Compose

Python i Node.js nije potrebno lokalno instalirati
ukoliko se projekat pokreće isključivo kroz Docker.

### 2. Kloniranje repozitorijuma

```bash
git clone https://github.com/aleksandarskopljak/DRS_tim16.git
cd DRS_tim16
```

### 3. Konfiguracija environment promenljivih

Kreirati lokalni `.env` fajl na osnovu `.env.example` fajla.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

U `.env` fajlu potrebno je zameniti podrazumevanu vrednost
`JWT_SECRET_KEY` jedinstvenim, nasumično generisanim
tajnim ključem.

Za lokalni ključ pokrenite sledeću komandu i rezultat upišite u
`JWT_SECRET_KEY` samo u lokalnom `.env` fajlu. Ako nemate Python na hostu,
istu komandu možete pokrenuti u Python kontejneru.

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Lokalni `.env` fajl ne sme se slati na GitHub. Sve instance istog sistema
moraju koristiti isti tajni ključ. Primer iz `.env.example` je nevažeći.

Pre prvog pokretanja generišite zasebnu lozinku za `POSTGRES_PASSWORD`
istom komandom i ažurirajte lozinku u lokalnom `DATABASE_URL`. Compose
sam formira adresu baze sa hostom `database`. Promena vrednosti u `.env`
ne menja lozinku u već inicijalizovanom PostgreSQL volumenu.

### 4. Pokretanje Docker kontejnera

```bash
docker compose up --build -d --wait
```

### 5. Provera statusa kontejnera

```bash
docker compose ps
```

Proverite svih šest kontejnera.

- drs_client
- drs_engine
- drs_database
- drs_redis
- drs_mailpit
- drs_email_worker

### 6. Migracije i prvi nalog

Pre prve registracije i posle promene šeme pokrenite iz korena projekta

```bash
docker compose exec engine flask --app run db upgrade
docker compose exec engine flask --app run db current
docker compose exec engine flask --app run db check
```

Proverite da je aktivna revizija označena sa `head` i da nema razlika
između modela i šeme. Health provera testira vezu, ali ne proverava tabele.
Na `/register` kreirajte HIKER nalog. Za ADMIN koristite zasebnu adresu i
[interaktivnu CLI komandu](#inicijalni-administrator-faza-7).

### 7. Pristup aplikaciji

| Komponenta | Adresa |
|---|---|
| React Client | http://localhost:5173 |
| Prijava | http://localhost:5173/login |
| Registracija | http://localhost:5173/register |
| Status sistema | http://localhost:5173/health |
| Moj profil | http://localhost:5173/profile |
| Zahtevi za ulogu autora | http://localhost:5173/role-requests |
| Planinarske staze | http://localhost:5173/trails |
| Administratorski panel | http://localhost:5173/admin |
| Lokalno sanduče Mailpit | http://127.0.0.1:8025 |
| Health API | http://localhost:5000/api/health |
| Dependencies API | http://localhost:5000/api/health/dependencies |

Početna stranica prikazuje prijavljenog korisnika i odjavu. Bez sesije
otvara se prijava. Na javnoj stranici `/health` proverite HTTP i Socket.IO
veze. Koristite `localhost` kao u `CLIENT_URL` zbog CORS provere.

PostgreSQL i Redis dostupni su Engine servisu kroz
internu Docker mrežu.

## Zajednički model korisnika i migracije

Modeli se uvoze preko `from app.models import User, UserRole`. Model `User`
koristi tabelu `users` sa automatski generisanim celobrojnim ključem `id`.
U drugim modelima koristite `db.Column(db.Integer, db.ForeignKey("users.id"))`.

Svaki korisnik ima jednu ulogu iz PostgreSQL tipa `user_role`, odnosno
`UserRole.HIKER`, `UserRole.AUTHOR` ili `UserRole.ADMIN`. Podrazumevana uloga
pri upisu je `HIKER` i u ORM-u i u bazi.

- Obavezni podaci su `first_name`, `last_name`, `email`, `password_hash`,
  `date_of_birth`, `gender`, `country`, `street` i `street_number`.
- Lozinku postavite preko `user.set_password(password)`, a proverite preko
  `user.check_password(password)`. Heš se generiše algoritmom scrypt.
- Email se čuva malim slovima bez okolnih razmaka. PostgreSQL okidač
  normalizuje i direktne SQL upise pre provere jedinstvenosti.
- `created_at` i `updated_at` koriste `timestamptz`. PostgreSQL čuva trenutke
  u UTC, a prikaz zavisi od vremenske zone sesije. Okidač pri izmeni
  automatski osvežava `updated_at`.
- Opciona slika je u `profile_image` (BYTEA), a njen MIME tip u
  `profile_image_content_type`. Slika se preuzima zasebnim autentifikovanim zahtevom.

### Primena migracija

Posle izgradnje i pokretanja kontejnera iz korena projekta, pre rada sa
modelima, izvršite sledeće komande. Health provera ne proverava šemu.

```bash
docker compose exec engine flask --app run db upgrade
docker compose exec engine flask --app run db current
```

Svi članovi koriste istu Alembic istoriju u `engine/migrations/`, počev od
revizije `7c466b99e408`. Ne pokrećite ponovo `db init`. Za izmenu šeme
prvo uskladite prethodne revizije, pa generišite i pregledajte novu migraciju.
Primer iz korena projekta uz pokrenute servise i svež Engine image koristi
bind mount kako bi fajl ostao u repozitorijumu.

```bash
docker compose run --rm -v "./engine:/app" engine flask --app run db migrate -m "opis izmene"
```

Sačuvajte novu reviziju uz model i ponovo izgradite Engine pre primene.
Povratak na `base` uklanja tabelu korisnika i dozvoljen je samo na praznoj,
izolovanoj testnoj bazi bez razvojnih podataka.

## Zajednički interfejsi za tim (Faza 2)

Svi članovi koriste sledeće ugovore.

### Pristup korisnicima

`from app.repositories.user_repository import UserRepository`

`UserRepository()` koristi postojeću `db.session`. U testu se može proslediti
izolovana sesija. Servis upravlja transakcijom, uključujući commit i rollback.

| Metoda | Rezultat |
|---|---|
| `get_by_id(user_id)` | User ili None |
| `get_by_email(email)` | User ili None nakon strip i lower |
| `email_exists(email)` | bool uz istu normalizaciju |
| `add(user)` | Dodaje objekat u sesiju bez commit-a |

Provera postojanja ne zamenjuje UNIQUE ograničenje u slučaju istovremenih upisa.

### Validacija i AuthUser

`app.schemas.auth_schema` izlaže `validate_registration(data)` i
`validate_login(data)`. Primaju JSON objekat preveden u Python dict.
Vraćaju novi rečnik ili podižu `ValidationError` sa mapom `fields`.
Sva polja registracije su obavezni neprazni stringovi. Dodatna polja,
uključujući role i id, nisu dozvoljena. Okolni razmaci se uklanjaju osim
kod lozinke, koja se čuva u izvornom obliku samo do hešovanja. Ulaz i
rezultat validacije ne zapisujte u logove.

| Polje | Pravilo |
|---|---|
| first_name, last_name, country | Do 100 znakova, podržan Unicode |
| email | Do 255 znakova, strip i lower, lokalni deo do 64 znaka, standardni ASCII oblik sa domenom i završnom oznakom od najmanje dva slova |
| password | 12–128 znakova, bez izmene razmaka ili veličine slova |
| date_of_birth | YYYY-MM-DD pre današnjeg UTC datuma, rezultat je Python date, bez uslova minimalne starosti |
| gender | MALE, FEMALE ili OTHER |
| street | Do 150 znakova |
| street_number | Do 20 znakova |

Prijava prima samo email i password. Lozinka mora biti neprazna i imati
najviše 128 znakova. Pravilo od 12 znakova važi samo za registraciju.

`serialize_auth_user(user)` za upisanog korisnika daje sledeći AuthUser oblik.

```json
{
  "id": 4,
  "first_name": "Ana",
  "last_name": "Ivić",
  "email": "ana@example.org",
  "role": "HIKER",
  "profile_image": "/api/users/4/profile-image",
  "created_at": "2026-12-14T12:00:00Z"
}
```

Uloga je HIKER, AUTHOR ili ADMIN. Vreme je ISO 8601 u UTC. Bez slike
`profile_image` je null. Putanja `/api/users/{id}/profile-image` je relativna
u odnosu na koren servera. Endpoint će implementirati član 2. Ne dodavati
drugi prefiks /api. Heš, slika u bajtovima i privatna profilna polja se izostavljaju.

### HTTP greške

`app.utils.responses` sadrži `error_response(code)` i
`validation_error_response(exc.fields)` za greške iz validatora.
Obe funkcije vraćaju Flask par (JSON odgovor, HTTP status). Polje
`fields` je opciono. Prosleđujte samo javne poruke validatora.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Podaci nisu ispravni.",
    "fields": {"email": "Email adresa nije ispravna."}
  }
}
```

| HTTP | Kodovi |
|---|---|
| 400 | VALIDATION_ERROR |
| 401 | INVALID_CREDENTIALS, UNAUTHORIZED, TOKEN_REVOKED, TOKEN_EXPIRED |
| 403 | FORBIDDEN |
| 404 | USER_NOT_FOUND |
| 409 | EMAIL_ALREADY_EXISTS |
| 429 | LOGIN_TEMPORARILY_BLOCKED |
| 500 | INTERNAL_ERROR (i za nepoznat kod) |
| 503 | SERVICE_UNAVAILABLE |

### Konfiguracija autentifikacije

Vrednosti se učitavaju iz okruženja pre primene testnih podešavanja.
Konačna konfiguracija se proverava pre inicijalizacije ekstenzija,
uključujući pokretanje Flask CLI migracija. Brojevi su pozitivni celi
brojevi do 2147483647, bez vodećih nula.

| Promenljiva | Podrazumevano | Značenje |
|---|---|---|
| JWT_SECRET_KEY | obavezna | Nasumično generisan ključ, najmanje 32 bajta za HS256 |
| JWT_ACCESS_TOKEN_EXPIRES_MINUTES | 30 | Flask-JWT-Extended dobija JWT_ACCESS_TOKEN_EXPIRES kao timedelta |
| JWT_ALGORITHM | HS256 | Podržani i HS384 i HS512 uz najmanje 48 odnosno 64 bajta |
| JWT_TOKEN_LOCATION | headers | Dozvoljen je samo prenos zaglavljem |
| JWT_HEADER_NAME | Authorization | Naziv HTTP zaglavlja |
| JWT_HEADER_TYPE | Bearer | Prefiks tokena |
| AUTH_MAX_FAILED_ATTEMPTS | 3 | Prag za blokadu |
| AUTH_LOCKOUT_SECONDS | 900 | Redis TTL blokade u sekundama |
| AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS | 900 | Redis TTL brojača u sekundama |

Dužina ključa ne garantuje slučajnost. Koristite generator iz uputstva
za pokretanje. Uz postojeći React klijent zadržite `JWT_HEADER_NAME=Authorization`
i `JWT_HEADER_TYPE=Bearer`. Promena ovih vrednosti zahteva usklađivanje klijenta.

## Registracija korisnika (Faza 3)

Javni endpoint `POST /api/auth/register` prima `Content-Type: application/json`.
Pošaljite svih devet polja prema pravilima iz odeljka o validaciji.

```json
{
  "first_name": "Ana",
  "last_name": "Ivić",
  "email": "ana@example.org",
  "password": "Primer samo za test 42!",
  "date_of_birth": "2000-02-29",
  "gender": "FEMALE",
  "country": "Srbija",
  "street": "Glavna",
  "street_number": "12A"
}
```

Odgovor 201 sadrži `message` i `user` u formatu AuthUser. Početna uloga je
`HIKER`, a `profile_image` je null. Registracija ne izdaje token.
Neispravan JSON, pogrešan tip sadržaja i nedozvoljena polja vraćaju
400 VALIDATION_ERROR. Zauzeta adresa vraća 409 EMAIL_ALREADY_EXISTS.
Za nedostupnu bazu očekujte 503 SERVICE_UNAVAILABLE, a za druge
neočekivane greške 500 INTERNAL_ERROR.

Servis koristi transakciju i PostgreSQL ograničenje `users_email_key`
za konkurentne upise. Ako se ime ograničenja izmeni migracijom,
uskladite i proveru u servisu i test konkurentne registracije.

## Prijava i zaštita REST ruta (Faza 4)

### Prijava

Javni `POST /api/auth/login` prihvata `Content-Type: application/json`.
Pošaljite samo email i lozinku prethodno registrovanog korisnika.

```json
{"email": "ana@example.org", "password": "Primer samo za test 42!"}
```

Uspešan odgovor (200, Cache-Control: no-store) ima sledeći oblik.
Token je u primeru zamenjen oznakom.

```json
{
  "access_token": "<JWT>",
  "token_type": "Bearer",
  "user": {
    "id": 4,
    "first_name": "Ana",
    "last_name": "Ivić",
    "email": "ana@example.org",
    "role": "HIKER",
    "profile_image": null,
    "created_at": "2026-12-14T12:00:00Z"
  }
}
```

Email se normalizuje kao pri registraciji. Pogrešna lozinka i nepoznat
email imaju ista pravila brojanja i vraćaju 401 INVALID_CREDENTIALS do praga. Neispravan JSON i greške
validacije vraćaju 400 VALIDATION_ERROR. Za nepoznatu adresu servis proverava
rezervni scrypt heš koji generiše jednom po procesu.

### Trenutni korisnik

Pošaljite dobijeni token u zaglavlju svakog zaštićenog zahteva.
Podrazumevani primer koristi JWT_HEADER_NAME i JWT_HEADER_TYPE iz konfiguracije.

```http
GET /api/auth/me HTTP/1.1
Authorization: Bearer <JWT>
```

Odgovor 200 sadrži samo polje `user` sa istim AuthUser formatom kao prijava,
ali sa trenutnim vrednostima iz baze. Ne stavljajte token u URL ili logove.
Van lokalnog razvoja koristite HTTPS.

Token traje podrazumevano 30 minuta. Flask-JWT-Extended proverava potpis
i rok važenja. `sub` je ID korisnika kao string, `exp` označava istek, a
`jti` identifikuje token. Podaci profila i uloga se ne upisuju u token.
Nedostajući ili neispravan token, nevažeći ID i obrisan korisnik vraćaju
401 UNAUTHORIZED. Istekli token vraća 401 TOKEN_EXPIRED. Nedostupnost baze
vraća 503 SERVICE_UNAVAILABLE, a neočekivana greška 500 INTERNAL_ERROR.

### Upotreba u ostalim modulima

Primeri za postojeći Blueprint `bp` u modulu člana tima (nisu registrovani
kao dodatne rute u aplikaciji).

```python
from app.middleware.auth import auth_required, get_current_user, roles_required
from app.models import UserRole

@bp.get("/primer")
@auth_required()
def primer():
    user = get_current_user()
    return {"id": user.id}

@bp.get("/samo-autor")
@roles_required(UserRole.AUTHOR)
def samo_autor():
    return {"id": get_current_user().id}

@bp.get("/autor-ili-admin")
@roles_required(UserRole.AUTHOR, UserRole.ADMIN)
def autor_ili_admin():
    return {"id": get_current_user().id}
```

- Autentifikacija proverava access token i preko UserRepository učitava
  korisnika iz PostgreSQL baze za tekući zahtev. Koristite `get_current_user()`
  unutar zaštićene rute. Ne prihvatajte identitet iz parametara klijenta.
- `roles_required` već uključuje autentifikaciju. Navedite jednu ili više
  dozvoljenih uloga. Ostali prijavljeni korisnici dobijaju 403 FORBIDDEN.
  ADMIN nema automatski prava autora. Promena uloge važi od narednog zahteva
  čak i ako klijent koristi isti token.
- Vlasništvo nad resursom proverava poslovni servis tog modula poređenjem
  identiteta trenutnog korisnika i vlasnika iz baze.
- Učitavanje korisnika može već otvoriti SQLAlchemy transakciju. Pri upisu
  koristite postojeću sesiju i upravljajte commit/rollback u servisu.

## Inicijalni administrator (Faza 7)

Iz korena projekta u PowerShell terminalu, sa podešenim okruženjem i
pristupom odgovarajućoj bazi, pokrenite sledeće komande. Pre kreiranja
naloga proverite da je migracija na oznaci `head`.

```powershell
docker compose up -d --build engine
docker compose exec engine flask --app run db upgrade
docker compose exec engine flask --app run db current
docker compose exec engine flask --app run create-admin
$LASTEXITCODE
```

Koristite interaktivni terminal bez preusmeravanja ulaza. Sva polja su
skrivena. Redom unesite ime, prezime, email, datum rođenja (YYYY-MM-DD),
pol (MALE, FEMALE ili OTHER), državu, ulicu, broj, lozinku (12–128 znakova)
i potvrdu lozinke. Koristite jedinstvenu lozinku iz menadžera lozinki.
Ne stavljajte je u argumente komande ili projektne fajlove.

Uspeh daje izlazni kod 0, greška nenulti kod. Za zauzet email komanda
odbija kreiranje bez promene uloge ili lozinke. Posle prekida veze proverite
ishod pre ponavljanja. Svaka nova adresa može dobiti zaseban ADMIN nalog.
Ograničite pristup Docker servisu i CLI-u na ovlašćene operatere.
Pokretanje aplikacije samo po sebi ne kreira administratora.

### Integracija za ostale članove tima

Administrator koristi isti `POST /api/auth/login` i Bearer zaglavlje kao
ostali korisnici. Javna registracija kreira samo HIKER naloge. Za
administrativne HTTP rute koristite `@roles_required(UserRole.ADMIN)`.
Za rute svih prijavljenih korisnika koristite `@auth_required()`.
Identitet uzmite iz `get_current_user()` nakon provere tokena. U servisnom
sloju zasebno proverite vlasništvo nad resursom gde je potrebno.
Ne preuzimajte ulogu iz tela zahteva. Testna administratorska ruta postoji
samo tokom testiranja.

## Odjava i opoziv access tokena (Faza 6)

```http
POST /api/auth/logout HTTP/1.1
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"message":"Odjava je uspješna."}
```

Telo nije potrebno. Identitet i token određuje samo validirano zaglavlje.
Brisanje lokalne kopije ne sprečava upotrebu drugih kopija. Odjava na serveru
opoziva sve kopije tog tokena. Ostali tokeni istog korisnika ostaju važeći.

Flask-JWT-Extended kroz `token_in_blocklist_loader` proverava svaki zaštićeni
HTTP zahtev, uključujući `/me`, odjavu, `auth_required` i `roles_required`.
Redis čuva samo `auth:revoked:<jti>` sa vrednošću `1`. Identifikator `jti`
je kanonski UUID v4 iz izdatog tokena. `exp` je vreme isteka u Unix sekundama.
Rok je `ceil(exp + JWT_DECODE_LEEWAY)` u sekundama (podrazumevano odstupanje 0).
Satovi aplikacije i Redis servisa moraju biti usklađeni. Ako je rok prošao
pri proveri neposredno pre upisa, odgovor je 401 TOKEN_EXPIRED. Ako istekne
tokom upisa, potvrđeni upis može vratiti 200 i zapis odmah isteći.

Atomski `SET key 1 NX EXAT rok` je tačka opoziva. Prvi upis uspeva, a
konkurentni ili kasniji pokušaji ne menjaju rok. Ponovna upotreba pre isteka
daje HTTP 401 i `{"error":{"code":"TOKEN_REVOKED","message":"Token je opozvan."}}`.
Nedostajući ili neispravan token daje 401 UNAUTHORIZED. Nedovoljna uloga daje
403 FORBIDDEN. Nedostupna baza ili Redis pri potrebnoj proveri, kao i nepotvrđen
upis, daju 503 SERVICE_UNAVAILABLE. Ako je odgovor izgubljen, zapis možda postoji.
Neočekivane greške daju 500 INTERNAL_ERROR.

Zahtev koji je već prošao proveru može završiti rad. WebSocket veze zahtevaju
posebnu autorizaciju i proveru opoziva. Gubitak ili izbacivanje ključeva može
ponovo omogućiti pristup do isteka tokena. Obezbedite perzistenciju, dovoljno
memorije i politiku bez izbacivanja ključeva.

### PowerShell provera odjave

Na lokalnom testnom servisu koristite postojeći testni nalog. Ne ispisujte token.

```powershell
$base = "http://localhost:5000/api/auth"
$c = Get-Credential -Message "Unesite testni email i lozinku"
$body = @{email=$c.UserName; password=$c.GetNetworkCredential().Password} | ConvertTo-Json
$login = Invoke-RestMethod "$base/login" -Method Post -ContentType application/json -Body $body
$h = @{Authorization="Bearer $($login.access_token)"}
Invoke-RestMethod "$base/me" -Headers $h
Invoke-RestMethod "$base/logout" -Headers $h -Method Post
try { Invoke-RestMethod "$base/me" -Headers $h } catch { $_.ErrorDetails.Message }
Remove-Variable c,body,login,h
```

Za automatsku proveru pratite odeljak „Backend testovi“. Posle svakog
restarta osvežite identifikator namenskog Redis procesa pre pokretanja pytest-a.

## Privremena blokada prijave (Faza 5)

Pravila važe za `POST /api/auth/login` i za postojeće i za nepostojeće
adrese. Prve dve pogrešne prijave vraćaju 401 INVALID_CREDENTIALS.
Treća pokreće blokadu. Tokom blokade čak i ispravna lozinka daje 429
bez JWT-a. Primer odgovora odmah po aktiviranju sa podrazumevanim vrednostima

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 900
Content-Type: application/json

{"error":{"code":"LOGIN_TEMPORARILY_BLOCKED","message":"Prijava je privremeno blokirana."}}
```

`Retry-After` daje preostali broj sekundi, zaokružen naviše iz Redis PTTL.
Ponovljeni pokušaji ne pomeraju rok. Posle isteka sledeća prijava počinje
novi ciklus. Neispravan JSON i greške validacije vraćaju 400 pre pristupa
Redis-u. Greške baze ili servera ne računaju se kao pogrešna lozinka.

### Stanje i redosled operacija

Sve instance koriste isti Redis i iste vrednosti iz okruženja. Ključ je
`auth:login:<sha256>`, gde je sufiks heksadecimalni SHA-256 nad UTF-8
bajtovima emaila nakon `strip().lower()`. Jedan ključ sprečava neslaganje
dva stanja. Ne čuva email, lozinku ili token. Heš nije šifrovanje i za
poznatu adresu moguće je izračunati isti ključ.

| Vrednost | Trajanje |
|---|---|
| Ključ ne postoji | Nema pokušaja ni blokade |
| Pozitivan broj ispod AUTH_MAX_FAILED_ATTEMPTS (3) | Fiksni prozor od prve greške, AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS (900 s) |
| `locked` | Novi rok od trenutka dostizanja praga, AUTH_LOCKOUT_SECONDS (900 s) |

Lua skripta prvo proverava blokadu pre PostgreSQL upita i scrypt provere.
Posle provere kredencijala drugi atomski poziv ponovo čita stanje. Aktivna
blokada uvek ima prednost. Pogrešna lozinka inicijalizuje brojač sa TTL-om,
uvećava ga uz očuvanje roka ili ga zamenjuje blokadom. Ispravna lozinka
briše samo neblokirani brojač.

Drugi poziv je tačka odluke. Ako blokada nastane pre njega, prijava se
odbija. Ako uspeh bude potvrđen prvi, naredna greška počinje novi ciklus.
Potpisivanje JWT-a se obavlja posle te odluke. Kasnija blokada ne poništava
već odobrenu prijavu ili postojeći token. Redis i izdavanje JWT-a nisu
jedna transakcija. Sve instance moraju imati pristup istom stanju.

Kada Redis nije dostupan ili stanje nije pouzdano, login vraća 503
SERVICE_UNAVAILABLE bez tokena i bez lokalne zamene. Klijent ne ponavlja
automatski operaciju posle nejasnog ishoda jer je Redis možda već izvršio
upis. Registracija ne zahteva Redis. `/api/auth/me` zahteva proveru opoziva. Zavisnosti sistema
i dalje se proveravaju kroz `/api/health/dependencies`.

Neko ko zna adresu može namerno izazvati privremenu blokadu tuđeg naloga.
Ograničenje po adresi ne pokriva veliki broj različitih adresa niti
garantuje zaštitu od iscrpljivanja resursa ili svih pokušaja pogađanja
lozinke. Gubitak ili izbacivanje ključeva iz Redis-a može ukloniti zaštitu
pre roka. Koristite odgovarajuću perzistenciju i pratite memoriju.

### Lokalna provera u PowerShell-u

Iz korena projekta pokrenite servis sa primenjenom migracijom. Koristite
samo lokalno testno okruženje. Primer koristi nasumičnu nepostojeću
adresu. Očekivani niz je 401, 401, 429, 429.

```powershell
docker compose up -d --build engine
docker compose exec engine flask --app run db upgrade
$email = "$([guid]::NewGuid().ToString('N'))@example.org"
$body = @{ email = $email; password = [guid]::NewGuid().ToString('N') } | ConvertTo-Json
$sha = [Security.Cryptography.SHA256]::Create()
$digest = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($email))
$sha.Dispose()
$key = "auth:login:" + ([BitConverter]::ToString($digest)).Replace("-", "").ToLowerInvariant()
1..4 | ForEach-Object {
    try {
        $null = Invoke-RestMethod -Uri "http://localhost:5000/api/auth/login" -Method Post -ContentType "application/json" -Body $body
    } catch {
        if (-not $_.Exception.Response) { throw }
        [int]$_.Exception.Response.StatusCode
        $_.Exception.Response.Headers
        $_.ErrorDetails.Message
    }
    docker compose exec -T redis redis-cli GET $key
    docker compose exec -T redis redis-cli TTL $key
}
```

Ključ ističe sam. Za automatizovane testove koristite izolovane servise
prema odeljku o testiranju. Iz direktorijuma `engine` sa već postavljenim
testnim promenljivama i instaliranim zavisnostima pokrenite

```powershell
python -m pytest -v tests/test_login_protection.py
python -m pytest -q
```

## Vremenska prognoza za stazu

`GET /api/trails/<id>/weather` zahteva `Authorization: Bearer <JWT>`.
Server koristi koordinate najviše tačke iz baze. Polje `weather` sadrži
`timezone`, trenutne uslove (`current`) i tri naredna lokalna dana (`days`),
počevši od sutra. Vreme i datumi su u ISO 8601 formatu u navedenoj zoni.
Nepostojeća staza vraća 404.

Posle JWT provere server iz baze čita trenutne koordinate vrha. Redis ključ
`weather:v1:<lat>:<lng>` koristi dve decimale (ROUND_HALF_UP). Staze sa istim
zaokruženim koordinatama dele prognozu. Promena zaokružene lokacije menja
oba ključa bez brisanja podataka koje koriste druge staze.

Glavni unos važi 1800 sekundi. Ako ga nema, server poziva Open-Meteo sa punim
koordinatama i pri uspehu upisuje i rezervu sa sufiksom `:backup` na 21600
sekundi. Oba roka teku od upisa. Svež odgovor ima `weather.stale=false`.
Ako poziv ne uspe ili odgovor nije ispravan, server vraća rezervu uz
`weather.stale=true` i originalno vreme prognoze, bez produženja roka.
Bez upotrebljive rezerve vraća 503 (`SERVICE_UNAVAILABLE`).
Greška keša ne blokira svež rezultat. Pravila provere JWT-a ostaju ista.

### Distribuirani circuit breaker za Open-Meteo

Svi procesi i lokacije dele stanje u Redis-u. Glavni keš se proverava prvi.
Lua skripte atomski dodeljuju dozvole i obrađuju rezultate poziva.
Promenljive u `.env` prihvataju pozitivne cele brojeve.

- U stanju CLOSED uspeh poništava brojač. Posle `WEATHER_BREAKER_THRESHOLD=5`
  uzastopnih grešaka (uključujući timeout i neispravan odgovor) nastupa OPEN.
- Tokom `WEATHER_BREAKER_OPEN_SECONDS=60` sekundi zahtevi bez svežeg keša
  dobijaju rezervu ili 503 bez poziva provajderu.
- Zatim jedan zahtev dobija probnu dozvolu (HALF_OPEN). Ostali koriste
  rezervu ili dobijaju 503. Uspeh vraća CLOSED i resetuje brojač, a greška
  ponovo pokreće ceo period OPEN.
- Dozvola ističe posle `WEATHER_BREAKER_PROBE_SECONDS=30` sekundi. Ako proces
  prestane da odgovara, drugi može preuzeti probu. Zakasneli rezultat ne
  menja stanje. Podesite rok iznad očekivanog trajanja HTTP poziva.

Ako Redis ne može da proveri dozvolu posle uspešne autentifikacije, servis
ne poziva Open-Meteo. Ako nema svežeg unosa, vraća rezervu ili 503.
Greška pri upisu stanja ne odbacuje dobijenu prognozu.

Za izolovane testove iz direktorijuma `engine` pokrenite
`python -m pip install -r requirements-test.txt` i `python -m pytest tests/weather`.
Testovi koriste FakeRedis i simulirane HTTP odgovore. Za integracione testove
potreban je i `redis-server` u PATH-u. Bez njega se ti testovi preskaču.
Svaki pokreće zaseban Redis preko privremenog Unix soketa bez TCP porta.

U korenskom fajlu `.env` podesite `OPEN_METEO_TIMEOUT_SECONDS=5`.
Vrednost je pozitivan broj sekundi (podrazumevano 5) za povezivanje i
čekanje između čitanja odgovora. Posle izmene ponovo pokrenite backend
ili primenite konfiguraciju komandom `docker compose up -d`.

### Weather Worker

Servis `weather-worker` pokreće `python -m app.workers.weather_worker` odmah
po startu i zatim svakih 1800 sekundi. SIGTERM i SIGINT zaustavljaju petlju
po završetku tekuće staze. Pokretanje i pregled logova:

```sh
docker compose up -d --build weather-worker
docker compose logs -f weather-worker
```

Dok modul praćenja nije povezan, produkcijski proces koristi prazan
`PreviewTracking()`. Ne čita ID-jeve iz okruženja, omiljenih staza ili
spiska svih staza. Nema upita za staze ni poziva Open-Meteo servisu.
Testovi direktno prosleđuju ID-jeve konstruktoru. Probni adapter samo
beleži simulaciju i vraća `PREVIEW`, bez oznaka isporuke.

#### Ugovor za buduću integraciju

1. Modul praćenja implementira `Tracking.followed_trail_ids()` i vraća
   jedinstvene ID-jeve staza sa aktivnim pratiocima. Pre upisa ponovo
   proverava da staza postoji i određuje trenutne pratioce na serveru.
2. `notify_followers(WarningEvent)` prima `trail_id`, `hazard` (thunderstorm,
   wind ili precipitation), `first_hour` i `last_hour` (uključive UTC granice
   u Unix sekundama). U jednoj transakciji upisuje obaveštenja za primaoce
   i trajni nalog za slanje (outbox). Za ponovljeni pokušaj ili produžetak
   epizode baza mora sprečiti duplikate po primaocu, stazi, opasnosti i
   preklapajućim satima, uz isti ID obaveštenja.
3. Adapter vraća `NotificationResult.COMMITTED` tek kada je transakcija
   potvrđena ili su odgovarajući zapisi već trajno sačuvani. Greška ili
   nepotvrđen ishod dopuštaju ponovni pokušaj. Redis oznaka potvrđuje
   obradu događaja, ne prijem poruke na uređaju.
4. Posle potvrde transakcije servis obaveštenja emituje događaj
   `weather_warning` sa ID-jem obaveštenja i poljima događaja samo u
   privatnu WebSocket sobu primaoca određenu iz proverene JWT sesije.
   Ponovni pokušaji koriste isti ID. Klijent po ponovnom povezivanju
   preuzima nepročitana obaveštenja iz baze i uklanja duplikate po ID-ju.

#### Prognoza i zaštita od duplikata

Koordinate dolaze iz baze. Satna prognoza koristi isti Redis i Open-Meteo
breaker kao REST ruta. Ključ lokacije ima dodatak `:hourly` i rok 1800 s.
Worker traži 26 UTC tačaka kako bi i posle prelaska u sledeći sat mogao
da proveri 24 predstojeća sata. Preskače nepotpun prozor i ne čita rezervu.
Pri nedostupnosti Redisa ne šalje upozorenja. Greška jedne staze ne
prekida proveru ostalih.

| Opasnost | Uslov po satu |
| --- | --- |
| Grmljavina | WMO kod 95, 96 ili 99 |
| Jak vetar na 10 m | Najmanje `WEATHER_WIND_KMH` (podrazumevano 60 km/h) |
| Obilne padavine | Najmanje `WEATHER_RAIN_MM_H` (podrazumevano 10 mm za sat) |

Pragovi su pozitivni brojevi. Uzastopni sati iste opasnosti čine jedan
događaj. Redis zaključavanje po stazi i lokaciji ističe za 120 s. Oznake
prijavljenih sati traju 25 sati i sprečavaju ponavljanje događaja koji se
preklapaju između ciklusa. Odvojene epizode se prijavljuju zasebno.
Ako adapter prijavi grešku, naredni ciklus može ponoviti pokušaj.
Trajna zaštita u bazi pokriva slučaj pada procesa između potvrde
transakcije i upisa oznaka u Redis, kao i istek zaključavanja tokom obrade.

## Docker komande

Pokretanje sistema:

```bash
docker compose up -d
```

Ponovna izgradnja sistema nakon izmene koda:

```bash
docker compose up --build -d
```

Zaustavljanje sistema:

```bash
docker compose down
```

Pregled logova:

```bash
docker compose logs -f
```

Pregled backend logova:

```bash
docker compose logs -f engine
```

Pregled frontend logova:

```bash
docker compose logs -f client
```

## Testiranje

### Backend testovi

Za integracione testove pokrenite zasebne kontejnere na lokalnom računaru.
Koristite Python 3.12 sa zavisnostima iz `engine/requirements.txt`. Ne menjajte
razvojne `REDIS_URL` i `DATABASE_URL`. Primer za Bash iz direktorijuma `engine/`
koristi privremene kontejnere bez razvojnih volumena. Sačekajte da PostgreSQL
bude spreman pre migracije.

```bash
export POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker run --rm -d --name drs-test-pg -p 127.0.0.1:55432:5432 -e POSTGRES_PASSWORD -e POSTGRES_DB=drs_test postgres:17-alpine
docker run --rm -d --name drs-test-redis -p 127.0.0.1:56379:6379 redis:7-alpine
export TEST_DATABASE_URL="postgresql+psycopg2://postgres:$POSTGRES_PASSWORD@127.0.0.1:55432/drs_test"
export TEST_REDIS_URL=redis://127.0.0.1:56379/0
export TEST_REDIS_RUN_ID="$(docker exec drs-test-redis redis-cli --raw INFO server | tr -d '\r' | sed -n 's/^run_id://p')"
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
docker exec drs-test-pg pg_isready -U postgres -d drs_test
DATABASE_URL="$TEST_DATABASE_URL" flask --app run db upgrade
python -m pytest -v
docker stop drs-test-redis drs-test-pg
```

Zajednički fixture za integracione testove zahteva PostgreSQL bazu sa
sufiksom `_test`, različitim imenom od razvojne baze i bez URL opcija.
Redis adresa mora biti oblika `redis://127.0.0.1:<port>/0`. Port mora biti
različit od 6379 i razvojnog porta, čak i za drugi naziv hosta ili broj baze.
Bez eksplicitnih testnih vrednosti priprema testa se prekida pre Redis komandi.

Uzmite `TEST_REDIS_RUN_ID` direktno iz namenskog kontejnera posle svakog
pokretanja. Nemojte ga izvoditi iz URL-a koji proveravate. Pre upisa fixture
poredi identitet procesa dobijen komandom `INFO server` sa očekivanim.
Čišćenje obuhvata samo ključeve generisane za konkretan test. Ne menjajte
kontejnere ili prosleđivanje portova dok testovi rade.

Četiri osnovna infrastrukturna testa obuhvataju

- Health endpoint.
- PostgreSQL i Redis integracija.
- WebSocket konekcija.
- WebSocket Ping/Pong komunikacija.

Cela komanda `python -m pytest -v` proverava i autentifikaciju, uloge,
konkurentne zahteve, greške zavisnosti i izolaciju podataka.

### Frontend testovi

```bash
docker compose exec client npm test
```

Testovi koriste simulirane odgovore. Za proveru stvarne veze prijavite se,
osvežite stranicu i proverite da je uloga sačuvana. Otvorite `/admin`
kao HIKER (očekuje se `/forbidden`) i kao ADMIN (pristup dozvoljen).
Posle odjave proverite da otvaranje `/protected` vodi na prijavu.

### Frontend build

```bash
docker compose exec client npm run build
```

### ESLint

```bash
docker compose exec client npm run lint
```

### Provera frontend ranjivosti

```bash
docker compose exec client npm audit
```

### Provera backend zavisnosti

```bash
docker compose exec engine python -m pip check
```

## Organizacija timskog rada

Glavna stabilna verzija projekta nalazi se na `main` grani.

Svaki član tima treba da kreira zasebnu granu za
implementaciju svoje funkcionalnosti.

Primeri naziva grana:

- feature/authentication
- feature/user-management
- feature/trail-management
- feature/hiking-diary
- feature/comments
- feature/weather-service
- feature/notifications
- feature/reports

Kreiranje nove grane:

```bash
git switch main
git pull origin main
git switch -c feature/naziv-funkcionalnosti
```

Slanje izmena:

```bash
git add .
git commit -m "feat: opis implementirane funkcionalnosti"
git push -u origin feature/naziv-funkcionalnosti
```

Integracija funkcionalnosti u glavnu granu vrši se
putem Pull Request-a nakon pregleda koda i testiranja.

## Bezbednost

- Lokalni `.env` fajlovi se ne čuvaju u Git repozitorijumu.
- JWT tajni ključ čuva se u environment promenljivama.
- PostgreSQL i Redis nisu direktno izloženi host mreži.
- Frontend nema direktan pristup bazama.
- CORS je ograničen na konfigurisanu adresu klijenta.
- Virtuelna okruženja i instalirane biblioteke ne šalju
  se na GitHub.

## Trenutno stanje projekta

### Implementirano

- [x] Inicijalizacija Git repozitorijuma
- [x] React frontend
- [x] Flask backend
- [x] Organizacija frontend i backend foldera
- [x] PostgreSQL integracija
- [x] Redis integracija
- [x] REST API komunikacija
- [x] Registracija korisnika preko REST API-ja
- [x] Redis evidencija neuspešnih prijava i privremena blokada
- [x] Odjava i opoziv tokena
- [x] JWT prijava, trenutni korisnik i autorizacija po ulogama
- [x] WebSocket komunikacija
- [x] Dockerizacija svih komponenti
- [x] Konfiguracija environment promenljivih
- [x] Backend i frontend automatski testovi
- [x] CLI za kreiranje administratora
- [x] Forme za prijavu i registraciju, obnova sesije i zaštita ruta
- [x] Provera statusa komponenti na `/health`
- [x] Projektna dokumentacija
- [x] Korisnički profil i profilna slika
- [x] Zahtevi za ulogu autora i istorija odluka
- [x] Administratorski panel i Socket.IO obaveštenja
- [x] Email worker i lokalni Mailpit
- [x] Upravljanje planinarskim stazama

### Planirane funkcionalnosti

- [ ] Dnevnik prelazaka
- [ ] Omiljene staze
- [ ] Praćenje staza
- [ ] Ocenjivanje i komentarisanje
- [ ] Pregled profila autora
- [ ] Vremenska prognoza
- [ ] Keširanje podataka i invalidacija keša
- [ ] Circuit breaker
- [ ] Upozorenja o nevremenu
- [ ] Real-time obaveštenja
- [ ] Slanje imejl obaveštenja
- [ ] Generisanje PDF izveštaja
- [ ] Korišćenje zasebnih procesa
- [ ] Pokretanje sistema na više računara

## Napomena

Trenutna verzija predstavlja funkcionalnu infrastrukturnu
osnovu za dalji timski razvoj.

Poslovne funkcionalnosti biće implementirane u narednim
fazama projekta.

Trenutna Docker konfiguracija namenjena je lokalnom
razvojnom okruženju, a ne produkcijskom okruženju.

---

Distribuirani računarski sistemi | Tim 16 | 2026/2027

## Frontend autentifikacija

U direktorijumu `client` koristite Node 24.15.0 ili noviji iz serije 24. Na Windows-u ažurirajte 24.14.1 zbog zahteva jsdom i w3c-xmlserializer. Pokrenite
`npm ci`, zatim `npm test`, `npm run build`, `npm run lint` i `npm audit`.
Vitest izvršava TypeScript i React testove u jsdom okruženju uz React
Testing Library. Testovi simuliraju API i Socket.IO. Za lokalni rad koristite
`npm run dev`. Vite promenljive su navedene u `client/.env.example`.

### Sesija

`main.tsx` postavlja BrowserRouter i AuthProvider. Komponente čitaju
`status`, `user`, opcionu funkciju `retry` i `clearSession` preko
`useAuth()` iz `src/hooks/useAuth.ts`. Hook zahteva AuthProvider.
Bez tokena stanje je `unauthenticated`. Provera počinje u stanju
`initializing`. Samo potvrđeni serverski odgovor daje `authenticated`.
Stanje `unavailable` blokira prikaz sadržaja i čuva token.
U `main.tsx` AuthProvider koristi `getCurrentUser` iz `src/api/auth.ts`.
Za integraciju
koristite sledeće operacije iz `useAuth()` unutar komponente.

- `await auth.register(input)` šalje devet polja RegisterRequest na
  POST /auth/register. Ne šalje ulogu i ne prijavljuje korisnika.
  Posle uspeha pozovite `navigate('/login', { replace: true })`.
  Prikažite `fields` za VALIDATION_ERROR i obradite EMAIL_ALREADY_EXISTS.
- `const path = await auth.login(input, location.state?.from)` poziva
  POST /auth/login. Po uspehu pozovite `navigate(path, { replace: true })`.
  Prihvataju se samo očekivana struktura korisnika i Bearer token.
  INVALID_CREDENTIALS ne briše sesiju. Posle tri greške server vraća
  429 LOGIN_TEMPORARILY_BLOCKED. Prikažite odbrojavanje samo ako postoji retryAfter.
- GET /auth/me obnavlja sesiju posle osvežavanja. Za 503 ili prekid mreže
  token ostaje sačuvan. Pozovite `auth.retry?.()` za novu proveru, uključujući
  osvežavanje uloge. Prikaz odražava poslednju potvrđenu ulogu. Backend
  proverava aktuelnu ulogu u bazi pri svakom zaštićenom zahtevu.
- `await auth.logout()` poziva POST /auth/logout sa trenutnim tokenom.
  Posle uspeha lokalna sesija je obrisana. TOKEN_EXPIRED i TOKEN_REVOKED
  označavaju već nevažeći token. Kod 503 ili mrežne greške prikažite poruku
  da opoziv nije potvrđen. Ponudite ponavljanje ili izričito lokalno brisanje
  preko `auth.clearSession()`. Ne prikazujte potvrdu serverskog opoziva.
- Zakašnjela prijava sa zastarelim rednim brojem daje SUPERSEDED.
  Promena verzije tokena sprečava da stari rezultat provere ili uspešne
  odjave zameni novu sesiju. INVALID_RESPONSE označava neispravan odgovor.
  API funkcije same ne upravljaju navigacijom.

`src/services/token.ts` drži token u memoriji i koristi sessionStorage za
obnovu nakon osvežavanja kartice. Ako je pristup skladištu blokiran, radi
samo memorija i raniji zapis možda neće moći da se ukloni. Ne čuvajte
uloge ili korisničke podatke kao dokaz identiteta. sessionStorage je dostupan
JavaScript-u i ne štiti od XSS napada. Ne beležite token niti Axios konfiguraciju.
`clearSession()` čisti lokalno stanje. Serverski opoziv zahteva uspešan logout.

### API i rute za tim

Uvozite podrazumevani klijent iz `src/api/client.ts` i ugovore iz
`src/types/auth.ts`. Koristite putanje relativne prema VITE_API_URL,
npr. `/auth/me`. Klijent proverava poreklo i prefiks API putanje pre dodavanja
Bearer zaglavlja. Prijava, registracija i health ne šalju token. Nema
automatskog ponavljanja zahteva. Samo 401 za nevažeći, istekao ili opozvan
trenutni token čisti sesiju. Greške imaju status (null bez odgovora), code,
message i opciono fields i retryAfter u sekundama. Flask izlaže Retry-After
preko Access-Control-Expose-Headers samo za dozvoljeni CLIENT_URL.
Za lokalni rad koristite isti protokol, host i port kao u toj postavci.

- `/health` prikazuje javni panel i postojeći Socket.IO health ping.
- `/` prikazuje ime, ulogu i odjavu. Bez potvrđene sesije vodi na prijavu.
- `/login`, `/register` i `/forbidden` su javne. Nepoznata ruta prikazuje 404 stranicu.
- Ugnjezdite prijavljene rute pod `<ProtectedRoute />` kao `/protected`.
- Za izbor uloga koristite `<RoleRoute allowed={['ADMIN']} />` kao za `/admin`.
  Ne postoji automatsko nasleđivanje drugih uloga.
- Pri preusmeravanju na prijavu čuva se `location.state.from`. Posle prijave
  ponovo pozovite `returnPath(location.state?.from)` pre navigacije. Proširite
  listu u `src/utils/returnPath.ts` samo poznatim internim putanjama.
  Nepoznate vrednosti vode na `/`. Query i fragment se ne prenose.

Frontend kontroliše prikaz. Backend mora proveriti token, trenutnu ulogu
i dozvole za svaki zaštićeni zahtev.


### Prijava, registracija i odjava

Pokrenite `docker compose up -d --build`, proverite migracije i otvorite
`http://localhost:5173/register`. Unesite sva polja, datum u prošlosti i
lozinku od 12 do 128 znakova. Potvrda se proverava samo u browseru.
Server određuje ulogu. Posle registracije prijavite se na `/login`.
Dugme sa okom menja vidljivost lozinke. Slanje je zaključano dok zahtev traje.

Kod blokade odbrojavanje koristi Retry-After za unetu adresu. Bez zaglavlja
prikazuje se poruka servera. Odbrojavanje važi dok je forma otvorena,
a Redis kontroliše blokadu i posle osvežavanja. Za proveru obnove sesije
osvežite početnu stranicu. Na `/admin` samo ADMIN ima pristup panelu.
Ako odjava nije potvrđena, ponovite je ili izaberite lokalno brisanje.
Lokalno brisanje ne opoziva token na serveru.

Za proveru formi u direktorijumu `client` pokrenite
`npm test -- src/pages/AuthPage.test.tsx`. Testovi koriste simulirani kontekst.

## Upravljanje korisnicima

Za lokalni rad pratite [pokretanje projekta](#pokretanje-projekta). Iz korena
projekta pokrenite `docker compose up --build -d --wait`, primenite migracije
komandom `docker compose exec engine flask --app run db upgrade` i proverite
`docker compose ps`. Za prvi administratorski nalog pokrenite
`docker compose exec engine flask --app run create-admin`. Za planinara
koristite registraciju na http://localhost:5173/register. Prijavite se na
`/login` i sa početne stranice izaberite funkciju dostupnu svojoj ulozi.

| Ruta | Pristup | Funkcije |
|---|---|---|
| `/profile` | HIKER, AUTHOR | Pregled i izmena podataka, dodavanje i zamena slike |
| `/role-requests` | HIKER, AUTHOR | Istorija, datumi, status i razlog odbijanja. Samo HIKER može podneti zahtev. |
| `/admin` | ADMIN | Pregled korisnika, brisanje uz potvrdu, filtriranje i obrada zahteva |
| `/trails` | Svi prijavljeni | Lista staza. AUTHOR može prikazati samo svoje. |
| `/trails/:id` | Svi prijavljeni | Detalji staze. Izmenu i brisanje vidi samo autor te staze. |
| `/trails/new` | AUTHOR | Kreiranje staze uz opcionu sliku |
| `/trails/:id/edit` | AUTHOR | Izmena sopstvene staze i zamena slike |

### REST ugovor

Putanje u tabeli imaju prefiks `/api`. Zaštićeni pozivi koriste zajednički
Axios klijent sa zaglavljem `Authorization: Bearer <access_token>`.

| Metod i putanja | Podaci i uspešan odgovor |
|---|---|
| `POST /auth/register`, `POST /auth/login` | Javna registracija (201) i prijava (200) |
| `GET /auth/me`, `POST /auth/logout` | Potvrda identiteta i uloge, odnosno opoziv tokena (200) |
| `GET /users/me`, `PATCH /users/me` | Sopstveni profil u polju `user` (200) |
| `POST /users/me/profile-image` | Multipart polje `image`, ažurirani profil (200) |
| `GET /users/{id}/profile-image` | Autentifikovano preuzimanje JPEG ili PNG slike (200) |
| `POST /role-requests` | HIKER šalje `{}`, odgovor sadrži `role_request` (201) |
| `GET /role-requests/me` | Sopstveni `role_requests` (200) |
| `GET /admin/users` | Lista `users` (200) |
| `DELETE /admin/users/{id}` | Brisanje naloga koji nema ulogu ADMIN, zajedno sa njegovim stazama (204) |
| `GET /admin/role-requests` | Svi zahtevi ili filter `?status=PENDING`, `APPROVED` ili `REJECTED` (200) |
| `POST /admin/role-requests/{id}/approve` | Telo `{}`, obrađeni zahtev (200) |
| `POST /admin/role-requests/{id}/reject` | JSON `{"rejection_reason":"Dopunite podatke."}`, obavezno 1–1000 znakova posle trimovanja (200) |
| `GET /trails` | Svi prijavljeni, lista `trails` od najnovije (200) |
| `GET /trails/me` | AUTHOR, sopstvena lista `trails` (200) |
| `GET /trails/{id}` | Svi prijavljeni, svi podaci u polju `trail` (200) |
| `POST /trails` | AUTHOR šalje JSON, odgovor sadrži `message` i `trail` (201) |
| `PATCH /trails/{id}` | Autor staze šalje samo polja koja menja, odgovor sadrži `message` i `trail` (200) |
| `DELETE /trails/{id}` | Autor staze trajno briše stazu (204) |
| `POST /trails/{id}/image` | Autor staze šalje multipart polje `image`, odgovor sadrži `message` i `trail` (200) |
| `GET /trails/{id}/image` | Svi prijavljeni, JPEG ili PNG slika staze (200) |

Polja, pravila i greške za staze su u odeljku
[Planinarske staze](#planinarske-staze).

Profil obuhvata `first_name`, `last_name`, `email`, `date_of_birth`, `gender`,
`country`, `street` i `street_number`. Zauzet email vraća 409. Klijent proverava
MIME tip i veličinu slike (više od 0 do 5 MiB). Server proverava sadržaj,
dimenzije do 4096 × 4096 i odbija animacije. Pregledač postavlja multipart
boundary. Klijent preuzima Blob, obrađuje i JSON greške i oslobađa privremeni
URL pri zameni slike, ponovnom pokušaju ili napuštanju stranice.

Dok postoji PENDING zahtev, novo slanje je blokirano. Posle REJECTED moguće je
ponovno slanje. Na konflikt 409 stranica ponovo učitava istoriju. Pri otvaranju
stranice ili izboru **Osvježi status** za APPROVED, klijent potvrđuje ulogu
preko `GET /api/auth/me` pre promene HIKER u AUTHOR u postojećoj sesiji.

### Socket.IO

Javni `/health` koristi događaje `health_ping` i `health_pong`. Panel otvara
zasebnu vezu na namespace `/admin` preko `VITE_SOCKET_URL` (lokalno
`http://localhost:5000`). JWT se prosleđuje kroz `auth: { token: accessToken }`
isključivo pri povezivanju, bez URL ili query parametara.

Događaj `role_request_created` nosi `{}` i pokreće REST osvežavanje zahteva
uz trenutni filter. Svako povezivanje osvežava obe liste. Ako veza pukne,
koristite **Poveži ponovo** ili **Osvježi podatke**. REST radi nezavisno od
Socket.IO veze. Promena sesije, odjava i izlazak iz panela uklanjaju listenere
i prekidaju vezu. Zakasneli odgovori prethodne sesije se ignorišu.

### Email worker i Mailpit

Odluka i poruka za podnosioca upisuju se u istoj transakciji. Compose servis
`email-worker` pokreće `python -m app.workers.email_worker` i obrađuje poruke
iz baze. HTTP 200 potvrđuje odluku. Prihvatanje poruke od SMTP servera samo
po sebi ne potvrđuje da je stigla u prijemno sanduče.

Lokalno koristite vrednosti iz `.env.example` za `SMTP_HOST=mailpit`,
`SMTP_PORT=1025`, `SMTP_SECURITY=none` i prazne `SMTP_USERNAME` i
`SMTP_PASSWORD`. Pregledajte poruke na http://127.0.0.1:8025 i proverite
`docker compose logs --tail=100 email-worker`. Lokalna dostava u Mailpit je
ručno proverena. Dostava preko spoljnog provajdera nije proverena.

| Promenljiva | Podrazumevano | Značenje |
|---|---|---|
| `SMTP_TIMEOUT_SECONDS` | 10 | Vremensko ograničenje SMTP veze |
| `EMAIL_WORKER_POLL_SECONDS` | 2 | Pauza kad nema poruke za obradu |
| `EMAIL_MAX_ATTEMPTS` | 5 | Broj pokušaja pre evidentiranja trajnog neuspeha |
| `EMAIL_RETRY_SECONDS` | 30 | Odlaganje sledećeg pokušaja |

Za stvarnog provajdera prvo proverite da red ne sadrži lokalne testne poruke.
U lokalnom korenskom `.env` podesite `SMTP_HOST`, `SMTP_FROM` na odobrenu
adresu pošiljaoca i par `SMTP_USERNAME` i `SMTP_PASSWORD` prema uputstvu
provajdera. Izaberite `SMTP_SECURITY=starttls` (obično port 587) ili
`SMTP_SECURITY=ssl` (obično 465) i odgovarajući `SMTP_PORT`. Autentifikacija
zahteva TLS. Čuvajte tajne van Gita i svih `VITE_*` promenljivih.
Primenite promene komandom `docker compose up -d --force-recreate email-worker`.
Za proveru koristite sopstvenu kontrolisanu adresu i proverite i log i sanduče.

### Završna provera modula

U PowerShell-u iz direktorijuma `client` pokrenite sledeće komande.

```powershell
npm.cmd test
npm.cmd run lint
npm.cmd run build
npm.cmd audit
```

Za backend koristite isključivo [izolovano testno okruženje](#backend-testovi)
sa zasebnom PostgreSQL bazom i Redis procesom. Iz `engine` u aktivnom virtuelnom
okruženju pokrenite `python -m pytest -q` i `python -m pip check`. Nikada
ne usmeravajte testove na razvojnu bazu ili razvojni Redis.

Za integracionu proveru koristite dva odvojena prozora sa zasebnim sesijama
i namenski nalog koji se sme obrisati.

1. Kao HIKER izmenite profil, zamenite sliku i proverite podatke posle osvežavanja.
2. Kao ADMIN otvorite panel sa filterom PENDING. Kao HIKER podnesite zahtev.
   Proverite automatski prikaz i blokadu ponovnog slanja.
3. Odbijte zahtev sa razlogom. Proverite istoriju i Mailpit, ponovite zahtev
   i odobrite ga. Proverite novu poruku i ulogu AUTHOR posle osvežavanja statusa.
4. Proverite da AUTHOR ne može poslati zahtev ili otvoriti panel. U panelu
   proverite filtere i osvežavanje posle ponovnog povezivanja.
5. Otkažite brisanje pa ga potvrdite samo za namenski nalog. Proverite da
   brisanje ADMIN naloga nije ponuđeno i da odjava štiti povratak na panel.

## Planinarske staze

Staze mogu da čitaju svi prijavljeni korisnici. Kreira ih samo AUTHOR, a menja
i briše samo autor te staze. ADMIN nema pravo izmene ni brisanja tuđih staza.
Putanje su u tabelama [ruta](#upravljanje-korisnicima) i
[REST ugovora](#rest-ugovor).

### Polja staze

`GET /api/trails/{id}` vraća objekat `trail` sledećeg oblika.

```json
{
  "trail": {
    "id": 7,
    "name": "Staza do Trema",
    "mountain_range": "Suva planina",
    "trail_type": "SUMMIT",
    "difficulty": "HARD",
    "length_km": 14.5,
    "elevation_gain_m": 1100,
    "estimated_duration_minutes": 420,
    "image": "/api/trails/7/image",
    "author": {"id": 4, "first_name": "Ana", "last_name": "Ivić"},
    "created_at": "2026-12-21T12:00:00Z",
    "highest_point_m": 1810,
    "highest_point_lat": 43.18,
    "highest_point_lng": 22.17,
    "recommended_season": "SUMMER",
    "recommended_time_of_day": "MORNING",
    "max_group_size": 12,
    "equipment": "Planinarske cipele i voda.",
    "route_description": "Opis rute.",
    "is_marked": true,
    "has_water_source": false,
    "has_mountain_hut": true,
    "kid_friendly": false,
    "pet_friendly": true,
    "updated_at": "2026-12-21T12:00:00Z"
  }
}
```

Liste `trails` sadrže samo polja od `id` do `created_at`. Bez slike `image` je
null. Vremena su ISO 8601 u UTC.

| Polje | Pravilo pri upisu |
|---|---|
| name, mountain_range | Neprazan tekst do 150 znakova |
| equipment | Neprazan tekst do 2000 znakova |
| route_description | Neprazan tekst do 10000 znakova |
| trail_type | CIRCULAR, ONE_WAY, SUMMIT, RIDGE ili RIVERSIDE |
| difficulty | EASY, MEDIUM ili HARD |
| recommended_season | SPRING, SUMMER, AUTUMN ili WINTER |
| recommended_time_of_day | MORNING, AFTERNOON, EVENING ili NIGHT |
| length_km | Broj veći od 0 do 9999.99, zaokružuje se na 2 decimale |
| elevation_gain_m | Ceo broj od 0 do 9000 |
| highest_point_m | Ceo broj od -500 do 9000 |
| highest_point_lat, highest_point_lng | Od -90 do 90, odnosno od -180 do 180, zaokružuje se na 6 decimala |
| estimated_duration_minutes | Ceo broj od 1 do 10080 |
| max_group_size | Ceo broj od 1 do 1000 |
| is_marked, has_water_source, has_mountain_hut, kid_friendly, pet_friendly | true ili false, podrazumevano false |

Pri kreiranju su obavezna sva polja iz tabele osim poslednjih pet. `PATCH`
zahteva najmanje jedno polje. Ostala polja, uključujući `id`, `author_id` i
`image`, nisu dozvoljena u JSON telu. Autor se uzima iz tokena. Za sliku važe
ista ograničenja kao za profilnu, a nova slika zamenjuje postojeću.

### Greške

| HTTP | Kod | Kada |
|---|---|---|
| 400 | VALIDATION_ERROR | Neispravni podaci ili slika, poruke su u `fields` |
| 403 | FORBIDDEN | Korisnik nema ulogu AUTHOR ili nije autor staze |
| 404 | TRAIL_NOT_FOUND | Staza ne postoji |
| 404 | TRAIL_IMAGE_NOT_FOUND | Staza ne postoji ili nema sliku |
| 413 | REQUEST_TOO_LARGE | JSON telo je veće od 64 KiB |
| 413 | TRAIL_IMAGE_TOO_LARGE | Zahtev sa slikom je prevelik |

Greške autentifikacije i dostupnosti servisa iste su kao za ostale rute.

### Pravilo brisanja i migracija

Strani ključ `trails.author_id` ima `ON DELETE CASCADE`. Kada administrator
obriše nalog autora, baza trajno briše i sve njegove staze sa slikama.

Tabelu `trails` kreira revizija `c7a1e5d93f42`, posle `b4e8d27f61a0`. Nove
migracije nastavljaju se na nju. Tabele koje pripadaju stazi treba da koriste
`db.ForeignKey("trails.id", ondelete="CASCADE")`. Bez toga postojeći zapisi
sprečavaju brisanje staze i njenog autora.
