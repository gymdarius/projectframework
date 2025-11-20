# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a distributed aerial combat simulation framework that integrates expert systems with neural network models for multi-agent decision-making in combat scenarios. The system consists of centralized servers, distributed clients, and sophisticated AI decision systems.

## Core Architecture

### Main Components
- **Integrated Server** (`integrated_server.py`): Central coordination server for distributed simulation
- **Integrated Client** (`integrated_client.py`): Aircraft clients with expert system or neural network decision-making
- **Expert System** (`expert/`): Comprehensive AI decision-making system for combat scenarios
- **Generators** (`generators.py`): Data generation system for training datasets
- **ArkSim Environment** (`env/pyarkservice/`): Simulation environment interface

### Key Directories
- `expert/` - Expert system modules (attack, defense, threat evaluation)
- `configs/` - YAML configuration files for all components
- `env/` - Environment interfaces and simulation services
- `data/` - Generated datasets and experiment data
- `logs/` - Application logs
- `scenarios/` - Combat scenario definitions
- `scripts/` - Utility scripts for data processing
- `superviselearning/` - Machine learning models and checkpoints
- `reinforcelearning/` - Reinforcement learning implementations

## Development Commands

### Environment Setup
```bash
# Install dependencies
pip install -r env/pyarkservice/requirements.txt
```

### Running Simulations

#### Distributed Mode (Server + Multiple Clients)
```bash
# Method 1: Use launch script (recommended)
python start_distributed_simulation.py

# Specify decision modes for each client
python start_distributed_simulation.py --decision_modes expert_system neural_network

# Method 2: Manual startup
# Terminal 1: Start server
python integrated_server.py --config configs/server_config.yaml

# Terminal 2-N: Start clients
python integrated_client.py --aircraft_id blue1 --config configs/client_config.yaml
python integrated_client.py --aircraft_id blue2 --config configs/client_neural_config.yaml
```

#### Demo Mode (Server Only)
```bash
python integrated_server.py --config configs/demo_config.yaml
```

### Data Generation
```bash
# Single run
python generators.py

# Batch execution with automatic process management
./run_generators.sh -c 10 -i 60  # 10 runs, 60 second intervals

# PowerShell equivalent (Windows)
powershell -ExecutionPolicy Bypass -File run_generators.ps1 -Count 10 -Interval 60
```

### Testing
```bash
# Run comprehensive expert system tests
python comprehensive_expert_test.py

# Run individual system tests (check test/ directory for specific tests)
python test/[specific_test].py
```

## Configuration System

### Server Configuration (`configs/server_config.yaml`)
- Network settings (host, port)
- ArkSim environment connection
- Scenario file paths
- Simulation parameters (max_steps, step_interval, auto_speed)

### Client Configuration
- `configs/client_config.yaml` - Expert system mode
- `configs/client_neural_config.yaml` - Neural network mode
- `configs/demo_config.yaml` - Demo mode settings

### Expert System Configuration
- `configs/generators.yaml` - Data generation parameters
- Expert system configurations are defined inline or in dedicated config files

## Key Data Formats

### State Representation
```python
state = {
    'our_aircrafts': [
        {
            'speed': float,      # m/s
            'height': float,     # m
            'heading': float,    # degrees (0-360)
            'position': [x, z]   # km, x-z plane
        }
    ],
    'enemies': [...],           # Same format as our_aircrafts
    'missiles': [
        {
            'position': [x, z],  # km, x-z plane
            'height': float,     # m
            'speed': float,      # m/s
            'target': int        # target aircraft ID
        }
    ]
}
```

### Action Format
```python
action = {
    'speed': float,           # Absolute speed (m/s)
    'height': float,          # Absolute height (m)
    'heading': float,         # Absolute heading (degrees)
    'position': [x, z],       # Absolute position (km)
    'do_maneuver': bool,      # Execute maneuver flag
    'launch_interceptor': bool # Launch missile flag
}
```

## Decision Systems

### Expert System
- **Attack Mode**: `behavior_tree` (fast) or `optimization` (precise)
- **Defense Mode**: `de` (differential evolution) or `bt` (behavior tree)
- Threat-based intelligent dispatch between attack/defense systems
- Configurable threat thresholds for system selection

### Neural Network
- MLP models for decision-making
- Feature extraction and normalization
- Model checkpoints stored in `superviselearning/checkpoints/`

## Development Workflow

### Adding New Features
1. Modify relevant configuration files in `configs/`
2. Update expert system modules in `expert/`
3. Test with single-client setup first
4. Validate with distributed simulation
5. Generate test datasets using `generators.py`

### Data Generation Pipeline
1. Configure parameters in `configs/generators.yaml`
2. Run `generators.py` or use batch script `run_generators.sh`
3. Generated datasets saved to `data/experiments/`
4. Use datasets for training or analysis

### Debugging
- Check logs in `logs/` directory
- Use demo mode for isolated testing
- Individual system testing available in `test/` directory
- Real-time output monitoring in batch execution scripts

## Important Notes

- **Unit System**: Mixed units - positions in km, heights in m, speeds in m/s, angles in degrees
- **Process Management**: Batch scripts include comprehensive process cleanup mechanisms
- **Fault Tolerance**: System designed to handle client disconnections gracefully
- **Scalability**: Supports multiple aircraft clients with different decision systems
- **Configuration**: Extensive YAML-based configuration system for all components

## Common Operations

### Scenario Modification
Edit scenario files in `scenarios/` directory and update server configuration to point to new scenarios.

### Model Training
1. Generate training data with `generators.py`
2. Use generated datasets with models in `superviselearning/` or `reinforcelearning/`
3. Save checkpoints for later use in neural network clients

### Performance Optimization
- Adjust simulation parameters (step_interval, auto_speed) in server config
- Tune expert system thresholds for optimal performance
- Use behavior tree modes for faster decisions in real-time scenarios