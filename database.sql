-- AgenceVoyage initialization script
-- Run this file directly or via init_db.py

-- 1. Drop & create database
DROP DATABASE IF EXISTS AgenceVoyage;
CREATE DATABASE AgenceVoyage;
USE AgenceVoyage;

-- 2. Tables
CREATE TABLE Proprietaire (
    codeP VARCHAR(10) PRIMARY KEY,
    pseudo VARCHAR(50),
    email VARCHAR(100),
    ville VARCHAR(50),
    anneeI DECIMAL(6,1)
);

CREATE TABLE Voiture (
    immat VARCHAR(10) PRIMARY KEY,
    modele VARCHAR(50),
    marque VARCHAR(50),
    categorie VARCHAR(50),
    couleur VARCHAR(20),
    places INT,
    achatA DECIMAL(6,1),
    compteur INT,
    prixJ DECIMAL(10,2),
    codeP VARCHAR(10),
    etat ENUM('disponible','en_location','en_reparation','indisponible') DEFAULT 'disponible',
    FOREIGN KEY (codeP) REFERENCES Proprietaire(codeP) ON DELETE SET NULL
);

CREATE TABLE Client (
    codeC VARCHAR(10) PRIMARY KEY,
    nom VARCHAR(50),
    prenom VARCHAR(50),
    age INT,
    permis VARCHAR(50),
    adresse VARCHAR(100),
    ville VARCHAR(50)
);

CREATE TABLE Location (
    codeC VARCHAR(10),
    immat VARCHAR(10),
    annee INT,
    mois INT,
    numloc VARCHAR(20),
    km INT,
    duree INT,
    villed VARCHAR(50),
    villea VARCHAR(50),
    dated DATE,
    datef DATE,
    note INT,
    avis VARCHAR(100),
    PRIMARY KEY (codeC, immat, numloc),
    FOREIGN KEY (codeC) REFERENCES Client(codeC) ON DELETE CASCADE,
    FOREIGN KEY (immat) REFERENCES Voiture(immat) ON DELETE CASCADE
);

CREATE TABLE ACCESS (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    login VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    access_level ENUM('L','E','U','D','T') DEFAULT 'L'
);

CREATE TABLE Historique_Voiture (
    id INT AUTO_INCREMENT PRIMARY KEY,
    immat VARCHAR(10),
    ancien_etat VARCHAR(20),
    nouvel_etat VARCHAR(20),
    date_changement TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    utilisateur VARCHAR(50),
    FOREIGN KEY (immat) REFERENCES Voiture(immat)
);

-- 3. Indexes & constraints
ALTER TABLE Client
    ADD CONSTRAINT chk_age CHECK (age >= 18 AND age <= 120);

ALTER TABLE Voiture
    ADD CONSTRAINT chk_places CHECK (places > 0 AND places <= 9),
    ADD CONSTRAINT chk_prixJ CHECK (prixJ > 0),
    ADD CONSTRAINT chk_compteur CHECK (compteur >= 0);

ALTER TABLE Location
    ADD CONSTRAINT chk_km CHECK (km >= 0),
    ADD CONSTRAINT chk_duree CHECK (duree >= 0),
    ADD CONSTRAINT chk_dates CHECK (datef >= dated OR datef IS NULL),
    ADD CONSTRAINT chk_note CHECK (note IS NULL OR (note >= 1 AND note <= 5));

CREATE INDEX idx_client_ville ON Client(ville);
CREATE INDEX idx_voiture_marque ON Voiture(marque);
CREATE INDEX idx_location_dates ON Location(dated, datef);

-- 4. Views
CREATE OR REPLACE VIEW V_Client AS
SELECT 
    c.codeC,
    c.prenom,
    c.nom,
    c.age,
    COALESCE(SUM(l.km), 0) AS distance
FROM Client c
LEFT JOIN Location l ON c.codeC = l.codeC
GROUP BY c.codeC, c.prenom, c.nom, c.age;

CREATE OR REPLACE VIEW V_Client55 AS
SELECT codeC, prenom, nom, age, permis, adresse, ville
FROM Client
WHERE age > 55
WITH CHECK OPTION;

-- 5. Procedures
DELIMITER //

CREATE PROCEDURE AttribuerNotes()
BEGIN
    DECLARE done INT DEFAULT FALSE;
    DECLARE v_codeC VARCHAR(10);
    DECLARE v_immat VARCHAR(10);
    DECLARE v_numloc VARCHAR(20);
    DECLARE v_km INT;
    DECLARE v_duree INT;
    DECLARE v_note INT;
    
    DECLARE cur CURSOR FOR 
        SELECT codeC, immat, numloc, km, duree 
        FROM Location 
        WHERE note IS NULL;
    
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = TRUE;
    
    OPEN cur;
    read_loop: LOOP
        FETCH cur INTO v_codeC, v_immat, v_numloc, v_km, v_duree;
        IF done THEN
            LEAVE read_loop;
        END IF;
        
        IF v_duree = 1 THEN
            SET v_note = NULL;
        ELSEIF v_km > 1000 AND v_duree > 50 THEN
            SET v_note = 5;
        ELSEIF v_km > 500 AND v_duree > 20 THEN
            SET v_note = 4;
        ELSEIF v_km > 200 AND v_duree > 7 THEN
            SET v_note = 3;
        ELSEIF v_km > 50 AND v_duree > 2 THEN
            SET v_note = 2;
        ELSE
            SET v_note = 1;
        END IF;
        
        UPDATE Location 
        SET note = v_note 
        WHERE codeC = v_codeC AND immat = v_immat AND numloc = v_numloc;
    END LOOP;
    CLOSE cur;
END //

CREATE PROCEDURE MettreAJourAvis()
BEGIN
    UPDATE Location
    SET avis = CASE
        WHEN note IS NULL THEN 'non évalué'
        WHEN note >= 4 THEN 'très satisfait'
        WHEN note = 3 THEN 'satisfait'
        WHEN note = 2 THEN 'moyen'
        ELSE 'insatisfait'
    END;
END //

CREATE PROCEDURE AnalyserClient(IN p_codeC VARCHAR(10))
BEGIN
    SELECT 
        c.codeC,
        c.nom,
        c.prenom,
        COUNT(DISTINCT l.immat) AS nb_vehicules_loues,
        SUM(l.duree) AS duree_totale,
        AVG(l.note) AS note_moyenne,
        SUM(l.km) AS km_total,
        COUNT(l.numloc) AS nb_locations
    FROM Client c
    LEFT JOIN Location l ON c.codeC = l.codeC
    WHERE c.codeC = p_codeC
    GROUP BY c.codeC, c.nom, c.prenom;
END //

DELIMITER ;

-- 6. Triggers
DELIMITER //

CREATE TRIGGER check_voiture_before_location
BEFORE INSERT ON Location
FOR EACH ROW
BEGIN
    DECLARE v_etat VARCHAR(20);
    SELECT etat INTO v_etat FROM Voiture WHERE immat = NEW.immat;
    IF v_etat IS NULL OR v_etat != 'disponible' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Voiture non disponible pour location';
    END IF;
    UPDATE Voiture SET etat = 'en_location' WHERE immat = NEW.immat;
END //

CREATE TRIGGER retour_voiture_after_update
AFTER UPDATE ON Location
FOR EACH ROW
BEGIN
    IF NEW.datef IS NOT NULL AND OLD.datef IS NULL THEN
        UPDATE Voiture 
        SET etat = 'disponible', compteur = compteur + NEW.km
        WHERE immat = NEW.immat;
    END IF;
END //

CREATE TRIGGER log_changement_etat
AFTER UPDATE ON Voiture
FOR EACH ROW
BEGIN
    IF OLD.etat != NEW.etat THEN
        INSERT INTO Historique_Voiture (immat, ancien_etat, nouvel_etat, utilisateur)
        VALUES (NEW.immat, OLD.etat, NEW.etat, USER());
    END IF;
END //

DELIMITER ;
