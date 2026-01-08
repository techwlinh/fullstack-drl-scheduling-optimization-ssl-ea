from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
import logging
from src.config import Settings
from src.data.preprocessing import DataPreprocessing
from src.data.warmup import GreedySimulation

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI()

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/run-simulation")
async def run_simulation(days: int = 1):
    logger.info(f"Running simulation for {days} days")
    settings = Settings()
    
    data_dir = os.path.join("data", settings.dataset.dataset_name)
    if not os.path.exists(data_dir):
        logger.error(f"Data directory not found: {data_dir}")
        return {"error": f"Data directory not found: {data_dir}"}

    data_preprocessing = DataPreprocessing(data_dir=data_dir)
    files = data_preprocessing.read_files()
    
    greedy = GreedySimulation(files=files)
    # Set the simulation limit
    greedy.sim_settings.run_to = 3600 * 24 * days
    
    # Run simulation
    greedy.dispatch()
    
    # Extract history from instance
    history = greedy.instance.history
    
    # Get metrics
    metrics = {
        "cost": greedy.instance.cost_function.cost,
        "done_lots": len(greedy.instance.done_lots),
        "total_lots": len(greedy.instance.lots),
        "current_time": greedy.instance.current_time,
        "current_time_days": greedy.instance.current_time_days
    }
    
    # Get machines for lanes
    machines = [
        {"idx": m.idx, "name": str(m.idx), "family": m.family} 
        for m in greedy.instance.machines
    ]
    
    logger.info(f"Simulation completed. History length: {len(history)}")
    
    return {
        "history": history,
        "metrics": metrics,
        "machines": machines
    }

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    # Use string reference to allow for better import handling if needed
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
