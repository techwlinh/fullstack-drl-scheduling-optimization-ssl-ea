import React, { useMemo, useRef, useState } from 'react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { useVirtualizer } from '@tanstack/react-virtual';

interface HistoryItem {
    machine_idx: number;
    machine_name: string;
    lot_ids: number[];
    lot_names: string[];
    lot_colors: string[];
    start_time: number;
    end_time: number;
    setup_time: number;
    step_name: string;
}

interface MachineItem {
    idx: number;
    name: string;
    family: string;
}

interface GanttChartProps {
    history: HistoryItem[];
    machines: MachineItem[];
    timeRange: [number, number];
    zoom?: number;
    highlightLotId?: string;
}

const ROW_HEIGHT = 45;
const BASE_TIME_SCALE = 0.05; // base pixels per second

export function GanttChart({ history, machines, timeRange, zoom = 1, highlightLotId = '' }: GanttChartProps) {
    const [minTime, maxTime] = timeRange;
    const duration = maxTime - minTime;
    const timeScale = BASE_TIME_SCALE * zoom;
    const width = duration * timeScale + 300; // Extra space for labels and padding

    const parentRef = useRef<HTMLDivElement>(null);
    const [scrollLeft, setScrollLeft] = useState(0);

    // Group history by machine for faster lookup during rendering
    const historyByMachine = useMemo(() => {
        const grouped = new Map<number, HistoryItem[]>();
        history.forEach(item => {
            if (!grouped.has(item.machine_idx)) {
                grouped.set(item.machine_idx, []);
            }
            grouped.get(item.machine_idx)!.push(item);
        });
        return grouped;
    }, [history]);

    // 1. Filter machines based on search criteria
    const effectiveMachines = useMemo(() => {
        if (!highlightLotId) return machines;

        // Find all machine IDs that process the searched lot
        const involvedMachineIdxs = new Set<number>();
        history.forEach(item => {
            const isMatch = (
                item.lot_ids.some(id => id.toString() === highlightLotId) ||
                item.lot_names.some(name => name.toLowerCase().includes(highlightLotId.toLowerCase()))
            );
            if (isMatch) {
                involvedMachineIdxs.add(item.machine_idx);
            }
        });

        return machines.filter(m => involvedMachineIdxs.has(m.idx));
    }, [machines, history, highlightLotId]);

    // Virtualization for machines (rows)
    const rowVirtualizer = useVirtualizer({
        count: effectiveMachines.length,
        getScrollElement: () => parentRef.current,
        estimateSize: () => ROW_HEIGHT,
        overscan: 5,
    });

    const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
        setScrollLeft(e.currentTarget.scrollLeft);
    };

    // Viewport calculation for horizontal clipping
    const viewportWidth = parentRef.current?.clientWidth || 2000;
    const visibleTimeStart = minTime + (Math.max(0, scrollLeft - 140)) / timeScale;
    const visibleTimeEnd = visibleTimeStart + viewportWidth / timeScale;

    // Detect unique lots in view for a "Dynamic Legend"
    const visibleLots = useMemo(() => {
        const lots = new Map<number, { name: string, color: string }>();
        rowVirtualizer.getVirtualItems().forEach(virtualRow => {
            const machine = effectiveMachines[virtualRow.index];
            const machineEvents = historyByMachine.get(machine.idx) || [];

            machineEvents.forEach(event => {
                // If event is in temporal viewport
                if (event.start_time <= visibleTimeEnd && event.end_time >= visibleTimeStart) {
                    event.lot_ids.forEach((id, i) => {
                        const name = event.lot_names[i];
                        // If searching, only include matching lots in legend
                        const isMatch = !highlightLotId || (id.toString() === highlightLotId || name.toLowerCase().includes(highlightLotId.toLowerCase()));
                        if (isMatch && !lots.has(id)) {
                            lots.set(id, { name, color: event.lot_colors[i] });
                        }
                    });
                }
            });
        });
        return Array.from(lots.entries()).slice(0, 50); // Limit to top 50 in view
    }, [rowVirtualizer.getVirtualItems(), visibleTimeStart, visibleTimeEnd, historyByMachine, effectiveMachines, highlightLotId]);

    return (
        <div className="flex flex-col h-full min-h-0 overflow-hidden bg-background">
            {/* Dynamic Legend / Top Info Bar */}
            <div className="flex items-center gap-4 px-6 py-2 border-b bg-muted/30 text-[10px] overflow-x-auto no-scrollbar shrink-0">
                <span className="font-bold text-muted-foreground uppercase whitespace-nowrap border-r pr-4">
                    {highlightLotId ? "Matched Lots" : "Visible Lots"} ({visibleLots.length}):
                </span>
                <div className="flex gap-4">
                    {visibleLots.map(([id, { name, color }]) => (
                        <div key={id} className="flex items-center gap-1.5 whitespace-nowrap">
                            <div className="w-2.5 h-2.5 rounded-full shadow-sm" style={{ backgroundColor: color }} />
                            <span className={`tracking-tight ${highlightLotId ? "font-black text-primary underline decoration-2 underline-offset-4" : "font-semibold text-muted-foreground"}`}>
                                #{id} <span className="opacity-60">{name}</span>
                            </span>
                        </div>
                    ))}
                    {visibleLots.length >= 50 && <span className="text-muted-foreground font-bold italic">...and more</span>}
                </div>
                {highlightLotId && (
                    <div className="ml-auto text-[9px] font-black bg-primary/20 text-primary px-2 py-1 rounded border border-primary/30 uppercase tracking-widest">
                        Focus Mode Active
                    </div>
                )}
            </div>

            <div
                ref={parentRef}
                className="flex-1 overflow-auto min-h-0 scrollbar-thin scrollbar-thumb-muted-foreground/20"
                onScroll={handleScroll}
            >
                <div
                    style={{
                        height: rowVirtualizer.getTotalSize(),
                        width: width,
                        position: 'relative',
                    }}
                >
                    {/* Time Header Grid (Day Markers) */}
                    <div className="sticky top-0 z-40 h-0 pointer-events-none">
                        {Array.from({ length: Math.ceil(duration / 3600 / 24) + 1 }).map((_, i) => (
                            <div
                                key={i}
                                className="absolute border-l border-foreground/10"
                                style={{
                                    left: (i * 24 * 3600 * timeScale) + 140,
                                    height: rowVirtualizer.getTotalSize()
                                }}
                            >
                                <div className="sticky top-0 bg-primary/10 text-primary px-2 py-0.5 text-[9px] font-black rounded-br-md whitespace-nowrap backdrop-blur-sm border-r border-b border-primary/20">
                                    DAY {i}
                                </div>
                            </div>
                        ))}
                    </div>

                    {/* Virtualized Rows */}
                    {rowVirtualizer.getVirtualItems().map((virtualRow) => {
                        const machine = effectiveMachines[virtualRow.index];
                        const events = historyByMachine.get(machine.idx) || [];

                        return (
                            <div
                                key={virtualRow.key}
                                className="absolute left-0 right-0 border-b border-muted/20 flex group hover:bg-muted/5 transition-colors"
                                style={{
                                    top: virtualRow.start,
                                    height: virtualRow.size,
                                }}
                            >
                                {/* Machine Label (Sticky Column) */}
                                <div
                                    className="sticky left-0 z-30 bg-background/95 backdrop-blur-sm border-r px-4 flex flex-col justify-center w-[140px] shrink-0 group-hover:bg-muted transition-colors border-muted-foreground/10"
                                >
                                    <div className="text-[10px] font-black leading-tight truncate text-foreground/90" title={machine.name}>
                                        {machine.name}
                                    </div>
                                    <div className="text-[9px] text-muted-foreground font-bold uppercase truncate opacity-60">
                                        {machine.family}
                                    </div>
                                </div>

                                {/* Row Content Wrapper */}
                                <div className="relative flex-1">
                                    <TooltipProvider>
                                        {events.map((event, idx) => {
                                            const isHighlighted = highlightLotId && (
                                                event.lot_ids.some(id => id.toString() === highlightLotId) ||
                                                event.lot_names.some(name => name.toLowerCase().includes(highlightLotId.toLowerCase()))
                                            );

                                            // If searching, only show matching lots
                                            if (highlightLotId && !isHighlighted) {
                                                return null;
                                            }

                                            // Dynamic horizontal clipping
                                            if (event.end_time < visibleTimeStart || event.start_time > visibleTimeEnd) {
                                                return null;
                                            }

                                            const startX = (event.start_time - minTime) * timeScale;
                                            const itemWidth = (event.end_time - event.start_time) * timeScale;
                                            const setupWidth = event.setup_time * timeScale;
                                            const mainLotColor = event.lot_colors[0] || 'hsl(220, 70%, 50%)';

                                            return (
                                                <React.Fragment key={idx}>
                                                    {event.setup_time > 0 && (
                                                        <div
                                                            className="absolute bg-amber-500/20 border-x border-amber-600/10"
                                                            style={{
                                                                left: startX,
                                                                top: 8,
                                                                width: Math.max(1, setupWidth),
                                                                height: ROW_HEIGHT - 16,
                                                            }}
                                                        />
                                                    )}
                                                    <Tooltip>
                                                        <TooltipTrigger asChild>
                                                            <div
                                                                className={`absolute border rounded-[2px] cursor-help transition-all shadow-sm
                                                                    ${isHighlighted ? 'z-40 ring-2 ring-primary ring-offset-1 scale-y-125 !opacity-100 shadow-2xl' : 'hover:scale-y-110 hover:z-20 opacity-80 hover:opacity-100'}
                                                                `}
                                                                style={{
                                                                    left: startX + setupWidth,
                                                                    top: 8,
                                                                    width: Math.max(2, itemWidth - setupWidth),
                                                                    height: ROW_HEIGHT - 16,
                                                                    backgroundColor: mainLotColor,
                                                                    borderColor: 'rgba(0,0,0,0.1)'
                                                                }}
                                                            />
                                                        </TooltipTrigger>
                                                        <TooltipContent side="top" className="bg-card/95 backdrop-blur-xl border-primary/30 p-4 shadow-2xl rounded-lg">
                                                            <div className="space-y-3 text-[11px] min-w-[180px]">
                                                                <div className="font-black border-b border-primary/10 pb-2 mb-2 flex items-center gap-3 text-xs uppercase tracking-tight">
                                                                    <div className="w-3 h-3 rounded-full shadow-inner" style={{ backgroundColor: mainLotColor }} />
                                                                    {event.step_name}
                                                                </div>
                                                                <div className="grid grid-cols-[70px,1fr] gap-x-3 gap-y-2">
                                                                    <span className="text-muted-foreground font-bold uppercase text-[9px] tracking-widest">LOT INFO</span>
                                                                    <div className="flex flex-wrap gap-1">
                                                                        {event.lot_ids.map((id, i) => {
                                                                            const name = event.lot_names[i];
                                                                            const isMatch = highlightLotId && (id.toString() === highlightLotId || name.toLowerCase().includes(highlightLotId.toLowerCase()));
                                                                            return (
                                                                                <span key={id} className={`px-1 rounded ${isMatch ? "bg-primary text-primary-foreground font-black" : "bg-muted font-bold text-foreground"}`}>
                                                                                    #{id} {name}
                                                                                </span>
                                                                            );
                                                                        })}
                                                                    </div>

                                                                    <span className="text-muted-foreground font-bold uppercase text-[9px] tracking-widest">DURATION</span>
                                                                    <span className="font-black text-foreground">{Math.round((event.end_time - event.start_time) / 60)} min</span>

                                                                    {event.setup_time > 0 && (
                                                                        <>
                                                                            <span className="text-amber-500 font-bold uppercase text-[9px] tracking-widest">SETUP</span>
                                                                            <span className="text-amber-600 font-black">{Math.round(event.setup_time / 60)} min</span>
                                                                        </>
                                                                    )}
                                                                </div>
                                                            </div>
                                                        </TooltipContent>
                                                    </Tooltip>
                                                </React.Fragment>
                                            );
                                        })}
                                    </TooltipProvider>
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
        </div>
    );
}
