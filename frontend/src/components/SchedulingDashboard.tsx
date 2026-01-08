import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { GanttChart } from './GanttChart';
import { Play, Loader2, BarChart3, Clock, Package, DollarSign, Settings2, RefreshCw, Search } from 'lucide-react';
import { Separator } from '@/components/ui/separator';
import { useMemo } from 'react';

export default function SchedulingDashboard() {
    const [days, setDays] = useState(1);
    const [loading, setLoading] = useState(false);
    const [data, setData] = useState<any>(null);
    const [machineFilter, setMachineFilter] = useState('');
    const [lotSearch, setLotSearch] = useState('');
    const [zoom, setZoom] = useState(1);

    const runSimulation = async () => {
        setLoading(true);
        try {
            const response = await fetch(`http://localhost:8000/run-simulation?days=${days}`);
            if (!response.ok) throw new Error('Simulation failed');
            const result = await response.json();
            setData(result);
        } catch (error) {
            console.error('Failed to run simulation:', error);
            alert('Failed to connect to backend. Make sure the FastAPI server is running on localhost:8000');
        } finally {
            setLoading(false);
        }
    };

    const metrics = data?.metrics;

    const filteredMachines = useMemo(() => {
        if (!data) return [];
        return data.machines.filter((m: any) =>
            m.name.toLowerCase().includes(machineFilter.toLowerCase()) ||
            m.family.toLowerCase().includes(machineFilter.toLowerCase())
        );
    }, [data, machineFilter]);

    return (
        <div className="flex flex-col h-screen bg-background text-foreground overflow-hidden">
            {/* Navbar */}
            <header className="flex items-center justify-between px-6 h-16 border-b shrink-0 bg-card">
                <div className="flex items-center gap-3">
                    <div className="p-2 bg-primary/10 rounded-lg">
                        <BarChart3 className="w-5 h-5 text-primary" />
                    </div>
                    <div>
                        <h1 className="text-lg font-bold leading-none">Scheduling Optimizer</h1>
                        <p className="text-[10px] text-muted-foreground uppercase tracking-wider font-semibold">Production Control Center</p>
                    </div>
                </div>

                <div className="flex items-center gap-6">
                    <div className="hidden md:flex items-center gap-4">
                        <div className="flex items-center gap-2 px-3 py-1 bg-muted/50 rounded-md border h-9">
                            <Search className="w-3.5 h-3.5 text-muted-foreground" />
                            <Input
                                placeholder="Filter machines..."
                                value={machineFilter}
                                onChange={(e) => setMachineFilter(e.target.value)}
                                className="w-32 border-none h-7 text-xs focus-visible:ring-0 bg-transparent px-1"
                            />
                        </div>
                        <div className="flex items-center gap-2 px-3 py-1 bg-muted/50 rounded-md border h-9">
                            <Search className="w-3.5 h-3.5 text-muted-foreground" />
                            <Input
                                placeholder="Highlight lot..."
                                value={lotSearch}
                                onChange={(e) => setLotSearch(e.target.value)}
                                className="w-32 border-none h-7 text-xs focus-visible:ring-0 bg-transparent px-1"
                            />
                        </div>
                        <div className="flex items-center gap-3 px-3 py-1 bg-muted/50 rounded-md border h-9 min-w-[140px]">
                            <span className="text-[10px] font-bold text-muted-foreground uppercase opacity-70">Zoom</span>
                            <input
                                type="range"
                                min="0.2"
                                max="10"
                                step="0.2"
                                value={zoom}
                                onChange={(e) => setZoom(parseFloat(e.target.value))}
                                className="flex-1 h-1.5 bg-muted rounded-lg appearance-none cursor-pointer accent-primary"
                            />
                        </div>
                    </div>

                    <Separator orientation="vertical" className="h-6" />

                    <div className="flex items-center gap-2 bg-muted/50 p-1 rounded-md border">
                        <div className="flex items-center gap-2 px-3 py-1 bg-background rounded shadow-sm">
                            <Settings2 className="w-3 h-3 text-muted-foreground" />
                            <span className="text-xs font-medium">Days:</span>
                            <Input
                                type="number"
                                value={days}
                                onChange={(e) => setDays(Math.max(1, Number(e.target.value)))}
                                className="w-16 h-7 bg-transparent border-none text-xs font-bold focus-visible:ring-0 px-1"
                                min={1}
                            />
                        </div>
                        <Button
                            onClick={runSimulation}
                            disabled={loading}
                            size="sm"
                            className="rounded-sm font-semibold shadow-lg hover:shadow-primary/20 active:scale-95 transition-all"
                        >
                            {loading ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Play className="w-4 h-4 mr-2 fill-current" />}
                            {data ? 'Re-run' : 'Simulate'}
                        </Button>
                    </div>

                    <div className="flex items-center gap-2 border-l pl-6">
                        <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                        <span className="text-xs font-medium text-muted-foreground uppercase tracking-tight">Backend Ready</span>
                    </div>
                </div>
            </header>

            <main className="flex-1 overflow-hidden p-6 gap-6 flex flex-col">
                {!data && !loading && (
                    <div className="flex-1 flex flex-col items-center justify-center border-2 border-dashed rounded-xl bg-muted/20">
                        <div className="p-6 bg-background rounded-full shadow-2xl mb-6 animate-bounce">
                            <RefreshCw className="w-12 h-12 text-primary/40" />
                        </div>
                        <h2 className="text-2xl font-bold bg-gradient-to-r from-primary to-indigo-500 bg-clip-text text-transparent">Configure & Run Simulation</h2>
                        <p className="text-muted-foreground mt-2 max-w-sm text-center">
                            Set the simulation duration in the toolbar above and click "Simulate" to analyze factory scheduling efficiency.
                        </p>
                    </div>
                )}

                {loading && (
                    <div className="flex-1 flex flex-col items-center justify-center">
                        <div className="relative">
                            <div className="w-24 h-24 border-4 border-primary/20 border-t-primary rounded-full animate-spin" />
                            <div className="absolute inset-0 flex items-center justify-center">
                                <BarChart3 className="w-8 h-8 text-primary animate-pulse" />
                            </div>
                        </div>
                        <h3 className="text-xl font-semibold mt-8 animate-pulse text-foreground/80">Crunching Numbers...</h3>
                        <p className="text-muted-foreground text-sm mt-1">Processing production lots and optimizing machine assignments</p>
                    </div>
                )}

                {data && !loading && (
                    <div className="flex-1 flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-700">
                        {/* Stats Cards */}
                        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 shrink-0">
                            <StatCard
                                title="Optimization Cost"
                                value={Math.round(metrics.cost).toLocaleString()}
                                icon={<DollarSign className="w-4 h-4 text-indigo-500" />}
                                description="Total tardiness and efficiency cost"
                            />
                            <StatCard
                                title="Lot Achievement"
                                value={`${metrics.done_lots} / ${metrics.total_lots}`}
                                icon={<Package className="w-4 h-4 text-emerald-500" />}
                                description="Completed vs total production lots"
                            />
                            <StatCard
                                title="Avg throughput"
                                value={(metrics.done_lots / Math.max(0.01, metrics.current_time_days)).toFixed(1)}
                                unit="/ day"
                                icon={<BarChart3 className="w-4 h-4 text-sky-500" />}
                                description="Production rate per 24h period"
                            />
                            <StatCard
                                title="Production Span"
                                value={`${Math.floor(metrics.current_time_days)}d ${Math.floor((metrics.current_time % 86400) / 3600)}h`}
                                icon={<Clock className="w-4 h-4 text-amber-500" />}
                                description="Simulated wall-clock time"
                            />
                        </div>

                        {/* Visualization Container */}
                        <Card className="flex-1 flex flex-col min-h-0 shadow-2xl overflow-hidden border-muted/50 glassmorphism">
                            <CardHeader className="flex flex-row items-center justify-between py-4 shrink-0 px-6 border-b">
                                <div className="flex items-center gap-2">
                                    <div className="w-2 h-6 bg-primary rounded-full" />
                                    <CardTitle className="text-lg">Factory Gantt View</CardTitle>
                                </div>
                                <div className="flex gap-4 text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                                    <div className="flex items-center gap-1.5"><div className="w-3 h-3 bg-amber-500/40 border border-amber-600/30 rounded-sm" /> Setup</div>
                                    <div className="flex items-center gap-1.5"><div className="w-3 h-3 bg-indigo-500 rounded-sm" /> Processing</div>
                                </div>
                            </CardHeader>
                            <CardContent className="flex-1 min-h-0 p-0 overflow-hidden flex flex-col">
                                <GanttChart
                                    history={data.history}
                                    machines={filteredMachines}
                                    timeRange={[0, metrics.current_time]}
                                    zoom={zoom}
                                    highlightLotId={lotSearch}
                                />
                            </CardContent>
                        </Card>
                    </div>
                )}
            </main>
        </div>
    );
}

function StatCard({ title, value, icon, description, unit }: any) {
    return (
        <Card className="shadow-md hover:shadow-lg transition-shadow border-muted/50">
            <CardHeader className="flex flex-row items-center justify-between pb-1 space-y-0 px-5 pt-5">
                <CardTitle className="text-xs font-bold text-muted-foreground uppercase tracking-wider">{title}</CardTitle>
                {icon}
            </CardHeader>
            <CardContent className="px-5 pb-5">
                <div className="flex items-baseline gap-1">
                    <div className="text-2xl font-black">{value}</div>
                    {unit && <span className="text-xs font-bold text-muted-foreground">{unit}</span>}
                </div>
                <p className="text-[10px] text-muted-foreground mt-1 font-medium">{description}</p>
            </CardContent>
        </Card>
    );
}
