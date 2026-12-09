# DRS – Tim 16 | Planinarske staze

## Opis projekta

Platforma za razmenu planinarskih staza i uspona.

Projekat se razvija u okviru predmeta Distribuirani računarski
sistemi na Fakultetu tehničkih nauka.

- Školska godina: 2026/2027
- Tim: 16
- Tema: Platforma za razmenu planinarskih staza i uspona

Trenutna verzija predstavlja početni projektni template
namenjen daljem timskom razvoju.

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

Sistem se sastoji od četiri osnovne komponente:

1. Client – korisnički interfejs.
2. Engine – obrada zahteva i poslovna logika.
3. Database – PostgreSQL baza za trajno čuvanje podataka.
4. Redis – keš baza i pomoćni bezbednosni podaci.

Client komunicira sa Engine servisom putem REST API-ja
i WebSocket komunikacije.

Engine pristupa PostgreSQL i Redis bazama.

Sve četiri komponente pokreću se u zasebnim Docker
kontejnerima.

```mermaid
flowchart LR
    Client["Client - React"]
    Engine["Engine - Flask"]
    Database["PostgreSQL"]
    Redis["Redis"]

    Client <-->|REST API / WebSocket| Engine
    Engine <-->|SQLAlchemy / CRUD| Database
    Engine <-->|Cache| Redis
```

## Struktura projekta

```text
DRS_tim16/
├── client/
│   ├── src/
│   │   ├── api/
│   │   ├── assets/
│   │   ├── components/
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
│   │   ├── config.py
│   │   ├── extensions.py
│   │   └── __init__.py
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

Lokalni `.env` fajl ne sme se slati na GitHub.

### 4. Pokretanje Docker kontejnera

```bash
docker compose up --build -d
```

### 5. Provera statusa kontejnera

```bash
docker compose ps
```

Potrebno je da budu pokrenuta četiri kontejnera:

- drs_client
- drs_engine
- drs_database
- drs_redis

### 6. Pristup aplikaciji

| Komponenta | Adresa |
|---|---|
| React Client | http://localhost:5173 |
| Flask Engine | http://localhost:5000 |
| Health API | http://localhost:5000/api/health |
| Dependencies API | http://localhost:5000/api/health/dependencies |

Na početnoj stranici aplikacije prikazuje se status
svih komponenti sistema i WebSocket komunikacije.

Sve stavke treba da imaju status Connected.

PostgreSQL i Redis dostupni su Engine servisu kroz
internu Docker mrežu.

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

```bash
docker compose exec engine python -m pytest -v
```

Trenutno su implementirana četiri automatska testa:

- Health endpoint.
- PostgreSQL i Redis integracija.
- WebSocket konekcija.
- WebSocket Ping/Pong komunikacija.

Rezultat početnog testiranja: 4/4 uspešna testa.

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
- [x] WebSocket komunikacija
- [x] Dockerizacija svih komponenti
- [x] Konfiguracija environment promenljivih
- [x] Osnovni automatski testovi
- [x] Početna stranica za proveru statusa komponenti
- [x] Projektna dokumentacija

### Planirane funkcionalnosti

- [ ] Registracija i autentifikacija korisnika
- [ ] Upravljanje korisničkim profilima
- [ ] Upravljanje korisničkim ulogama
- [ ] Administratorski panel
- [ ] Upravljanje planinarskim stazama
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
