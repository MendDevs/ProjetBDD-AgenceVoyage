import streamlit as st
import mysql.connector
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import os
from typing import Optional, Dict, List, Tuple

# Configuration and setup
st.set_page_config(
    page_title="Agence de Voyage Dashboard",
    page_icon="🚗",
    layout="wide"
)

# Database connection management
@st.cache_resource
def init_connection():
    return mysql.connector.connect(
        host=st.secrets.get("mysql_host", "localhost"),
        user=st.secrets.get("mysql_user", "root"),
        password=st.secrets.get("mysql_password", ""),
        database="AgenceVoyage"
    )

@st.cache_data(ttl=600)
def run_query(query: str, params: tuple = None) -> pd.DataFrame:
    with init_connection().cursor(dictionary=True) as cur:
        if params:
            cur.execute(query, params)
        else:
            cur.execute(query)
        return pd.DataFrame(cur.fetchall())

# Data loading functions
def load_locations() -> pd.DataFrame:
    return run_query("""
        SELECT l.*, c.nom, c.prenom, v.marque, v.modele
        FROM Location l
        JOIN Client c ON l.codeC = c.codeC
        JOIN Voiture v ON l.immat = v.immat
        ORDER BY l.dated DESC
    """)

def load_clients() -> pd.DataFrame:
    return run_query("SELECT * FROM Client ORDER BY nom, prenom")

def load_voitures() -> pd.DataFrame:
    return run_query("SELECT * FROM Voiture ORDER BY marque, modele")

def load_proprietaires() -> pd.DataFrame:
    return run_query("SELECT * FROM Proprietaire ORDER BY pseudo")

# Visualization functions
def plot_locations_by_month(df: pd.DataFrame) -> go.Figure:
    monthly = df.groupby(['annee', 'mois']).size().reset_index(name='count')
    monthly['date'] = pd.to_datetime(monthly[['annee', 'mois']].assign(day=1))
    fig = px.line(monthly, x='date', y='count', 
                  title='Nombre de locations par mois',
                  labels={'count': 'Nombre de locations', 'date': 'Date'})
    return fig

def plot_popular_cars(df: pd.DataFrame) -> go.Figure:
    car_counts = df.groupby(['marque', 'modele']).size().reset_index(name='count')
    car_counts['car'] = car_counts['marque'] + ' ' + car_counts['modele']
    fig = px.bar(car_counts.nlargest(10, 'count'), x='car', y='count',
                 title='Top 10 des voitures les plus louées',
                 labels={'count': 'Nombre de locations', 'car': 'Voiture'})
    return fig

def plot_city_matrix(df: pd.DataFrame) -> go.Figure:
    city_matrix = pd.crosstab(df['villed'], df['villea'])
    fig = px.imshow(city_matrix, 
                    title='Matrice des trajets entre villes',
                    labels=dict(x='Ville d\'arrivée', y='Ville de départ', color='Nombre de trajets'))
    return fig

# CRUD Operations
def add_client(nom: str, prenom: str, age: int, permis: str, 
               adresse: str, ville: str) -> bool:
    try:
        conn = init_connection()
        cursor = conn.cursor()
        # Generate new client code
        cursor.execute("SELECT MAX(codeC) FROM Client")
        last_code = cursor.fetchone()[0]
        new_code = f"C{int(last_code[1:]) + 1}"
        
        cursor.execute("""
            INSERT INTO Client (codeC, nom, prenom, age, permis, adresse, ville)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (new_code, nom, prenom, age, permis, adresse, ville))
        conn.commit()
        return True
    except Exception as e:
        st.error(f"Erreur lors de l'ajout du client: {str(e)}")
        return False

def add_location(codeC: str, immat: str, km: int, duree: int,
                villed: str, villea: str, dated: datetime) -> bool:
    try:
        conn = init_connection()
        cursor = conn.cursor()
        
        # Generate new location number
        cursor.execute("SELECT MAX(numloc) FROM Location WHERE codeC = %s", (codeC,))
        last_num = cursor.fetchone()[0]
        if last_num:
            num = int(last_num.split('-')[1]) + 1
        else:
            num = 1
        numloc = f"{codeC}-{num}"
        
        # Insert location
        cursor.execute("""
            INSERT INTO Location (codeC, immat, annee, mois, numloc, km, duree,
                                villed, villea, dated, datef)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (codeC, immat, dated.year, dated.month, numloc, km, duree,
              villed, villea, dated, dated + timedelta(days=duree)))
        conn.commit()
        return True
    except Exception as e:
        st.error(f"Erreur lors de l'ajout de la location: {str(e)}")
        return False

# Main app layout
def main():
    st.title("🚗 Agence de Voyage Dashboard")
    
    # Sidebar navigation
    page = st.sidebar.radio("Navigation", 
        ["Dashboard", "Locations", "Clients", "Voitures", "Analyses"])
    
    if page == "Dashboard":
        col1, col2 = st.columns(2)
        
        # Load data
        locations_df = load_locations()
        
        with col1:
            st.plotly_chart(plot_locations_by_month(locations_df), use_container_width=True)
            st.plotly_chart(plot_city_matrix(locations_df), use_container_width=True)
        
        with col2:
            st.plotly_chart(plot_popular_cars(locations_df), use_container_width=True)
            
            # Quick stats
            st.subheader("Statistiques rapides")
            stats = pd.DataFrame({
                "Metric": ["Nombre total de locations", "Kilométrage total", "Note moyenne"],
                "Value": [
                    len(locations_df),
                    f"{locations_df['km'].sum():,} km",
                    f"{locations_df['note'].mean():.1f}/5"
                ]
            })
            st.table(stats)
    
    elif page == "Locations":
        st.header("Gestion des Locations")
        
        tab1, tab2 = st.tabs(["Liste des locations", "Nouvelle location"])
        
        with tab1:
            locations = load_locations()
            st.dataframe(
                locations[[
                    'numloc', 'nom', 'prenom', 'marque', 'modele',
                    'dated', 'datef', 'km', 'note'
                ]]
            )
        
        with tab2:
            with st.form("new_location"):
                clients = load_clients()
                voitures = load_voitures()
                
                client = st.selectbox(
                    "Client",
                    options=clients['codeC'].tolist(),
                    format_func=lambda x: f"{clients[clients['codeC']==x]['nom'].iloc[0]} {clients[clients['codeC']==x]['prenom'].iloc[0]}"
                )
                
                voiture = st.selectbox(
                    "Voiture",
                    options=voitures[voitures['etat']=='disponible']['immat'].tolist(),
                    format_func=lambda x: f"{voitures[voitures['immat']==x]['marque'].iloc[0]} {voitures[voitures['immat']==x]['modele'].iloc[0]}"
                )
                
                col1, col2 = st.columns(2)
                with col1:
                    km = st.number_input("Kilométrage prévu", min_value=0)
                    dated = st.date_input("Date de début")
                    villed = st.text_input("Ville de départ")
                
                with col2:
                    duree = st.number_input("Durée (jours)", min_value=1)
                    villea = st.text_input("Ville d'arrivée")
                
                if st.form_submit_button("Enregistrer"):
                    if add_location(client, voiture, km, duree, villed, villea, dated):
                        st.success("Location enregistrée avec succès!")
                        st.experimental_rerun()
    
    elif page == "Clients":
        st.header("Gestion des Clients")
        
        tab1, tab2 = st.tabs(["Liste des clients", "Nouveau client"])
        
        with tab1:
            clients = load_clients()
            st.dataframe(clients)
        
        with tab2:
            with st.form("new_client"):
                col1, col2 = st.columns(2)
                with col1:
                    nom = st.text_input("Nom")
                    prenom = st.text_input("Prénom")
                    age = st.number_input("Âge", min_value=18, max_value=120)
                
                with col2:
                    permis = st.text_input("Numéro de permis")
                    ville = st.text_input("Ville")
                    adresse = st.text_input("Adresse")
                
                if st.form_submit_button("Ajouter"):
                    if add_client(nom, prenom, age, permis, adresse, ville):
                        st.success("Client ajouté avec succès!")
                        st.experimental_rerun()
    
    elif page == "Voitures":
        st.header("Gestion des Voitures")
        voitures = load_voitures()
        
        # Add filters
        col1, col2, col3 = st.columns(3)
        with col1:
            marque_filter = st.multiselect(
                "Marque",
                options=sorted(voitures['marque'].unique())
            )
        with col2:
            etat_filter = st.multiselect(
                "État",
                options=sorted(voitures['etat'].unique())
            )
        with col3:
            categorie_filter = st.multiselect(
                "Catégorie",
                options=sorted(voitures['categorie'].unique())
            )
        
        # Apply filters
        if marque_filter:
            voitures = voitures[voitures['marque'].isin(marque_filter)]
        if etat_filter:
            voitures = voitures[voitures['etat'].isin(etat_filter)]
        if categorie_filter:
            voitures = voitures[voitures['categorie'].isin(categorie_filter)]
        
        st.dataframe(voitures)
    
    elif page == "Analyses":
        st.header("Analyses Détaillées")
        
        analyses = st.selectbox(
            "Type d'analyse",
            ["Performance des voitures", "Analyse des clients", "Analyse géographique"]
        )
        
        if analyses == "Performance des voitures":
            locations = load_locations()
            voitures = load_voitures()
            
            # Calcul des métriques par voiture
            perf = locations.groupby('immat').agg({
                'km': 'sum',
                'duree': 'sum',
                'note': 'mean'
            }).round(2)
            
            perf = perf.merge(voitures[['immat', 'marque', 'modele']], 
                            left_index=True, right_on='immat')
            
            st.plotly_chart(
                px.scatter(perf, x='km', y='note', 
                          size='duree',
                          hover_data=['marque', 'modele'],
                          title="Performance des voitures"),
                use_container_width=True
            )
            
            st.dataframe(perf)
        
        elif analyses == "Analyse des clients":
            # Load V_Client view
            clients = run_query("""
                SELECT * FROM V_Client 
                ORDER BY distance DESC
            """)
            
            st.plotly_chart(
                px.histogram(clients, x='age', 
                           title="Distribution de l'âge des clients"),
                use_container_width=True
            )
            
            st.dataframe(clients)
        
        elif analyses == "Analyse géographique":
            locations = load_locations()
            
            # Carte des trajets (simplifié - nécessiterait des coordonnées GPS)
            city_counts = locations['villed'].value_counts().reset_index()
            city_counts.columns = ['ville', 'departs']
            
            st.plotly_chart(
                px.bar(city_counts, x='ville', y='departs',
                      title="Nombre de départs par ville"),
                use_container_width=True
            )
            
            # Matrice des trajets
            st.plotly_chart(plot_city_matrix(locations), use_container_width=True)

if __name__ == "__main__":
    main()