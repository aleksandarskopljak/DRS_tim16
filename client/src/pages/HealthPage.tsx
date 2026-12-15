import { useEffect, useState } from 'react';
import { getHealth } from '../api/health';
import type { HealthResponse } from '../api/health';
import socket from '../services/socket';
import '../App.css';

function HealthPage() {
    const [health, setHealth] = useState<HealthResponse | null>(null);
    const [socketConnected, setSocketConnected] = useState(false);
    const [error, setError] = useState('');

    useEffect(() => {
        let active = true;

        getHealth()
            .then((data) => {
                if (active) setHealth(data);
            })
            .catch(() => {
                if (active) setError('Backend nije dostupan.');
            });

        const handleConnect = () => {
            socket.emit('health_ping');
        };

        const handlePong = () => {
            setSocketConnected(true);
        };

        const handleDisconnect = () => {
            setSocketConnected(false);
        };

        socket.on('connect', handleConnect);
        socket.on('health_pong', handlePong);
        socket.on('disconnect', handleDisconnect);
        socket.on('connect_error', handleDisconnect);

        socket.connect();

        return () => {
            active = false;
            socket.off('connect', handleConnect);
            socket.off('health_pong', handlePong);
            socket.off('disconnect', handleDisconnect);
            socket.off('connect_error', handleDisconnect);
            socket.disconnect();
        };
    }, []);

    const components = [
        {
            name: 'React Client',
            connected: true,
        },
        {
            name: 'Flask Engine',
            connected: health !== null,
        },
        {
            name: 'PostgreSQL',
            connected: health?.database === 'connected',
        },
        {
            name: 'Redis',
            connected: health?.redis === 'connected',
        },
        {
            name: 'WebSocket',
            connected: socketConnected,
        },
    ];

    return (
        <main className="dashboard">
            <header>
                <span className="subtitle">DRS — TIM 16</span>
                <h1>Planinarske staze</h1>
                <p>Platforma za razmenu planinarskih staza i uspona</p>
            </header>

            <section className="status-panel">
                <h2>Status komponenti</h2>

                {components.map((component) => (
                    <div className="status-row" key={component.name}>
                        <span>{component.name}</span>

                        <span
                            className={
                                component.connected
                                    ? 'status online'
                                    : 'status offline'
                            }
                        >
                            {component.connected
                                ? 'Connected'
                                : 'Not connected'}
                        </span>
                    </div>
                ))}

                {error && <p className="error">{error}</p>}
            </section>

            <footer>
                Distribuirani računarski sistemi — 2026/2027
            </footer>
        </main>
    );
}

export default HealthPage;