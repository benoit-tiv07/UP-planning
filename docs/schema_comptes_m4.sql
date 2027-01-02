-- Tables des comptes utilisateurs, rôles et droits (partie M4).
--
-- À exécuter dans la base `upplanning` créée avec schema_upplanning.sql :
--     mariadb upplanning < docs/schema_comptes_m4.sql
-- (ou à fusionner dans schema_upplanning.sql, une fois validé avec M3.)
--
-- Mêmes conventions que le schéma de M3 : InnoDB, utf8mb4_unicode_ci,
-- clés primaires id_<table au singulier>, table de liaison <singulier>_<pluriel>.
-- Les droits d'un rôle (commandes autorisées) sont dans dispatcher.py.

USE `upplanning`;

--
-- Table structure for table `comptes`
-- sel et hache : PBKDF2-SHA256 en hexadécimal (voir authentification.py).
--

CREATE TABLE IF NOT EXISTS `comptes` (
  `id_compte` int(11) NOT NULL AUTO_INCREMENT,
  `identifiant` varchar(100) NOT NULL,
  `sel` varchar(64) NOT NULL,
  `hache` varchar(128) NOT NULL,
  PRIMARY KEY (`id_compte`),
  UNIQUE KEY `identifiant` (`identifiant`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Table structure for table `roles`
--

CREATE TABLE IF NOT EXISTS `roles` (
  `id_role` int(11) NOT NULL AUTO_INCREMENT,
  `nom` varchar(50) NOT NULL,
  PRIMARY KEY (`id_role`),
  UNIQUE KEY `nom` (`nom`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Table structure for table `compte_roles` (un compte peut avoir plusieurs rôles)
--

CREATE TABLE IF NOT EXISTS `compte_roles` (
  `id_compte` int(11) NOT NULL,
  `id_role` int(11) NOT NULL,
  PRIMARY KEY (`id_compte`,`id_role`),
  KEY `id_role` (`id_role`),
  CONSTRAINT `compte_roles_ibfk_1` FOREIGN KEY (`id_compte`) REFERENCES `comptes` (`id_compte`) ON DELETE CASCADE,
  CONSTRAINT `compte_roles_ibfk_2` FOREIGN KEY (`id_role`) REFERENCES `roles` (`id_role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Table structure for table `compte_enseignant`
-- Relie un compte à un enseignant, avec le nom écrit comme dans ADE.
--

CREATE TABLE IF NOT EXISTS `compte_enseignant` (
  `id_compte` int(11) NOT NULL,
  `nom_ade` varchar(150) NOT NULL,
  PRIMARY KEY (`id_compte`),
  CONSTRAINT `compte_enseignant_ibfk_1` FOREIGN KEY (`id_compte`) REFERENCES `comptes` (`id_compte`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

--
-- Rôles de l'application (mêmes noms que DROITS_PAR_ROLE dans dispatcher.py)
--

INSERT IGNORE INTO `roles` (`nom`) VALUES
  ('secretaire'),
  ('directeur_etudes'),
  ('enseignant'),
  ('responsable_apprentissage'),
  ('chef_departement'),
  ('administration');
