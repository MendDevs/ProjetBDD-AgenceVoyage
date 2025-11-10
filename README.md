# Agence de Voyage - Database Project

This project implements a car rental agency database system with MySQL and Streamlit.

## Requirements

- Python 3.8+
- MySQL 8.0+
- virtualenv (optional but recommended)

## Setup with Virtual Environment (Recommended)

1. Create and activate a virtual environment:
```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
## On macOS/Linux:
source venv/bin/activate
## On Windows:
# .\venv\Scripts\activate

# Your prompt should change to show (venv) at the beginning
```

2. Install Python requirements in the virtual environment:
```bash
pip install -r requirements.txt
```

3. Initialize the database (creates schema and imports data):
```bash
python init_db.py
```

4. Create a .streamlit/secrets.toml file with your MySQL credentials:
```toml
mysql_host = "localhost"
mysql_user = "your_username"
mysql_password = "your_password"
```

5. Run the Streamlit application:
```bash
streamlit run app.py
```

This will open the dashboard in your default web browser.

## Deactivating the Virtual Environment

When you're done working on the project:
```bash
deactivate
```

## Running Without Virtual Environment (Not Recommended)

If you prefer not to use a virtual environment, you can install dependencies globally:
```bash
pip install -r requirements.txt
python init_db.py
streamlit run app.py
```

## Project Structure

- `database.sql` - Complete database schema (tables, views, procedures, triggers)
- `init_db.py` - Database initializer script
- `my_sql_app.py` - Main application with CRUD operations and visualizations
- CSV files:
  - `client.csv` - Client data
  - `voiture.csv` - Vehicle data  
  - `proprietaire.csv` - Owner data
  - `location.csv` - Rental data

## Database Schema

The database consists of the following main tables:
- `Client` - Customer information
- `Voiture` - Vehicle details
- `Proprietaire` - Vehicle owner data
- `Location` - Rental records
- `ACCESS` - User access control
- `Historique_Voiture` - Vehicle state change history

Views:
- `V_Client` - Client summary with total distance
- `V_Client55` - Clients over 55 years old

## Features

- Complete CRUD operations for all entities
- Data visualization and analytics
- Transaction management
- Access control system
- Vehicle state tracking
- Automated rating system

## Development

To contribute:
1. Fork the repository
2. Create a feature branch
3. Make changes following the existing code style
4. Submit a pull request

## Notes

- Default MySQL connection is to localhost with root user
- CSV files must be in the same directory as the scripts
- See inline documentation for detailed usage