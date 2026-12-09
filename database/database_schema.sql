-- =====================================================================================
-- University Lost and Found Management System - complete MySQL schema
-- Database: university_lost_and_found   (MySQL 8.0 or newer, InnoDB, utf8mb4_unicode_ci)
--
-- Generated with mysqldump from a database that was built by the project's Django
-- migrations, so it matches the Django models exactly. It contains:
--   * every table, with primary keys, foreign keys, unique keys, indexes and CHECK rules
--   * the two read-only views lost_items and found_items
--   * the 8 default categories and the 8 starter campus locations
--   * the django_migrations rows, so Django knows this schema is already up to date
--
-- You normally do NOT need this file: "python manage.py migrate" builds the same schema.
-- Use it to study the design, or to create the tables without running Django first.
-- After loading it, "python manage.py migrate" reports that nothing needs to be applied
-- (it only fills Django's own permission tables).
--
-- How to load it (run database_setup.sql first; it creates the empty database and user):
--   mysql -u root -p university_lost_and_found < database_schema.sql
--
-- Safe to run twice: it never drops a table and never deletes rows
-- (CREATE TABLE IF NOT EXISTS, INSERT IGNORE). Meant for an EMPTY database.
-- =====================================================================================

CREATE DATABASE IF NOT EXISTS university_lost_and_found
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE university_lost_and_found;


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `admin_activity_logs` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `admin_email` varchar(254) COLLATE utf8mb4_unicode_ci NOT NULL,
  `action` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `target_type` varchar(30) COLLATE utf8mb4_unicode_ci NOT NULL,
  `target_id` bigint unsigned DEFAULT NULL,
  `created_at` datetime(6) NOT NULL,
  `admin_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `admin_activity_logs_admin_id_c3a06b0f_fk_users_id` (`admin_id`),
  KEY `admin_logs_target_idx` (`target_type`,`target_id`),
  KEY `admin_logs_action_idx` (`action`,`created_at` DESC),
  KEY `admin_logs_created_idx` (`created_at` DESC),
  CONSTRAINT `admin_activity_logs_admin_id_c3a06b0f_fk_users_id` FOREIGN KEY (`admin_id`) REFERENCES `users` (`id`),
  CONSTRAINT `admin_activity_logs_chk_1` CHECK ((`target_id` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `auth_group` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `auth_group_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `group_id` int NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_group_permissions_group_id_permission_id_0cd325b0_uniq` (`group_id`,`permission_id`),
  KEY `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` (`permission_id`),
  CONSTRAINT `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `auth_group_permissions_group_id_b120cbf9_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `auth_permission` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `content_type_id` int NOT NULL,
  `codename` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_permission_content_type_id_codename_01ab375a_uniq` (`content_type_id`,`codename`),
  CONSTRAINT `auth_permission_content_type_id_2f476e4b_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `authtoken_token` (
  `key` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created` datetime(6) NOT NULL,
  `user_id` bigint NOT NULL,
  PRIMARY KEY (`key`),
  UNIQUE KEY `user_id` (`user_id`),
  CONSTRAINT `authtoken_token_user_id_35299eff_fk_users_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `categories` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`),
  UNIQUE KEY `categories_name_ci_unique` ((lower(`name`)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `claims` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `proof` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `proof_photo` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `status` varchar(12) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `reviewed_at` datetime(6) DEFAULT NULL,
  `claimant_id` bigint NOT NULL,
  `item_id` bigint NOT NULL,
  `reviewed_by_id` bigint DEFAULT NULL,
  `admin_remarks` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `one_claim_per_user_per_item` (`item_id`,`claimant_id`),
  KEY `claims_claim_claimant_id_4f35e26a_fk_users_id` (`claimant_id`),
  KEY `claims_claim_reviewed_by_id_e94f2df7_fk_users_id` (`reviewed_by_id`),
  KEY `claims_status_idx` (`status`,`created_at` DESC),
  CONSTRAINT `claims_claim_claimant_id_4f35e26a_fk_users_id` FOREIGN KEY (`claimant_id`) REFERENCES `users` (`id`),
  CONSTRAINT `claims_claim_item_id_5afda052_fk_items_id` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `claims_claim_reviewed_by_id_e94f2df7_fk_users_id` FOREIGN KEY (`reviewed_by_id`) REFERENCES `users` (`id`),
  CONSTRAINT `claims_decided_has_review_time` CHECK (((`status` in (_utf8mb4'pending',_utf8mb4'under_review')) or (`reviewed_at` is not null))),
  CONSTRAINT `claims_status_valid` CHECK ((`status` in (_utf8mb4'pending',_utf8mb4'under_review',_utf8mb4'approved',_utf8mb4'rejected',_utf8mb4'completed')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `django_admin_log` (
  `id` int NOT NULL AUTO_INCREMENT,
  `action_time` datetime(6) NOT NULL,
  `object_id` longtext COLLATE utf8mb4_unicode_ci,
  `object_repr` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `action_flag` smallint unsigned NOT NULL,
  `change_message` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `content_type_id` int DEFAULT NULL,
  `user_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `django_admin_log_content_type_id_c4bce8eb_fk_django_co` (`content_type_id`),
  KEY `django_admin_log_user_id_c564eba6_fk_users_id` (`user_id`),
  CONSTRAINT `django_admin_log_content_type_id_c4bce8eb_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`),
  CONSTRAINT `django_admin_log_user_id_c564eba6_fk_users_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`),
  CONSTRAINT `django_admin_log_chk_1` CHECK ((`action_flag` >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `django_content_type` (
  `id` int NOT NULL AUTO_INCREMENT,
  `app_label` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `model` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `django_content_type_app_label_model_76bd3d3b_uniq` (`app_label`,`model`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `django_migrations` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `app` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `applied` datetime(6) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `django_session` (
  `session_key` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `session_data` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `expire_date` datetime(6) NOT NULL,
  PRIMARY KEY (`session_key`),
  KEY `django_session_expire_date_a5c62663` (`expire_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `item_photos` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `image` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `item_id` bigint NOT NULL,
  `uploaded_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `items_itemphoto_item_id_45b55226_fk_items_item_id` (`item_id`),
  CONSTRAINT `items_itemphoto_item_id_45b55226_fk_items_item_id` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `item_returns` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `status` varchar(10) COLLATE utf8mb4_unicode_ci NOT NULL,
  `return_date` datetime(6) DEFAULT NULL,
  `remarks` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  `claim_id` bigint NOT NULL,
  `item_id` bigint NOT NULL,
  `claimant_id` bigint NOT NULL,
  `verified_by_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `claim_id` (`claim_id`),
  UNIQUE KEY `item_id` (`item_id`),
  KEY `item_returns_claimant_id_1c28d185_fk_users_id` (`claimant_id`),
  KEY `item_returns_verified_by_id_6054b519_fk_users_id` (`verified_by_id`),
  CONSTRAINT `item_returns_claim_id_1515fe65_fk_claims_id` FOREIGN KEY (`claim_id`) REFERENCES `claims` (`id`),
  CONSTRAINT `item_returns_claimant_id_1c28d185_fk_users_id` FOREIGN KEY (`claimant_id`) REFERENCES `users` (`id`),
  CONSTRAINT `item_returns_item_id_66594c62_fk_items_id` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `item_returns_verified_by_id_6054b519_fk_users_id` FOREIGN KEY (`verified_by_id`) REFERENCES `users` (`id`),
  CONSTRAINT `item_returns_completed_has_date` CHECK (((`status` = _utf8mb4'pending') or (`return_date` is not null))),
  CONSTRAINT `item_returns_status_valid` CHECK ((`status` in (_utf8mb4'pending',_utf8mb4'completed')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `items` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `item_type` varchar(5) COLLATE utf8mb4_unicode_ci NOT NULL,
  `date` date NOT NULL,
  `description` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `status` varchar(10) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `category_id` bigint NOT NULL,
  `reporter_id` bigint NOT NULL,
  `location_id` bigint NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  `title` varchar(120) COLLATE utf8mb4_unicode_ci NOT NULL,
  `identifying_features` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  KEY `items_item_category_id_98ac533d_fk_items_category_id` (`category_id`),
  KEY `items_item_reporter_id_44f250e1_fk_users_id` (`reporter_id`),
  KEY `items_item_location_id_601afffa_fk_items_location_id` (`location_id`),
  KEY `items_search_idx` (`status`,`item_type`,`created_at` DESC),
  KEY `items_date_idx` (`date`),
  CONSTRAINT `items_item_category_id_98ac533d_fk_items_category_id` FOREIGN KEY (`category_id`) REFERENCES `categories` (`id`),
  CONSTRAINT `items_item_location_id_601afffa_fk_items_location_id` FOREIGN KEY (`location_id`) REFERENCES `locations` (`id`),
  CONSTRAINT `items_item_reporter_id_44f250e1_fk_users_id` FOREIGN KEY (`reporter_id`) REFERENCES `users` (`id`),
  CONSTRAINT `items_item_type_valid` CHECK ((`item_type` in (_utf8mb4'lost',_utf8mb4'found'))),
  CONSTRAINT `items_status_valid` CHECK ((`status` in (_utf8mb4'pending',_utf8mb4'listed',_utf8mb4'closed')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `locations` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`),
  UNIQUE KEY `locations_name_ci_unique` ((lower(`name`)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `notifications` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `message` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `user_id` bigint NOT NULL,
  `notification_type` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `item_id` bigint DEFAULT NULL,
  `claim_id` bigint DEFAULT NULL,
  `is_read` tinyint(1) NOT NULL,
  `read_at` datetime(6) DEFAULT NULL,
  `email_sent` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `claims_notification_item_id_1c8e17d8_fk_items_id` (`item_id`),
  KEY `claims_notification_claim_id_216f3b38_fk_claims_claim_id` (`claim_id`),
  KEY `notifications_user_idx` (`user_id`,`is_read`,`created_at` DESC),
  CONSTRAINT `claims_notification_claim_id_216f3b38_fk_claims_claim_id` FOREIGN KEY (`claim_id`) REFERENCES `claims` (`id`),
  CONSTRAINT `claims_notification_item_id_1c8e17d8_fk_items_id` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `claims_notification_user_id_2821ddbf_fk_users_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `users` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `password` varchar(128) COLLATE utf8mb4_unicode_ci NOT NULL,
  `last_login` datetime(6) DEFAULT NULL,
  `is_superuser` tinyint(1) NOT NULL,
  `email` varchar(254) COLLATE utf8mb4_unicode_ci NOT NULL,
  `full_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `is_staff` tinyint(1) NOT NULL,
  `date_joined` datetime(6) NOT NULL,
  `student_id` varchar(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `phone_number` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `role` varchar(10) COLLATE utf8mb4_unicode_ci NOT NULL,
  `updated_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `student_id` (`student_id`),
  KEY `users_role_idx` (`role`),
  CONSTRAINT `users_role_matches_is_staff` CHECK ((((`is_staff` = 0x01) and (`role` = _utf8mb4'admin')) or ((`is_staff` = 0x00) and (`role` = _utf8mb4'user'))))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `users_groups` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `group_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `accounts_user_groups_user_id_group_id_59c0b32f_uniq` (`user_id`,`group_id`),
  KEY `accounts_user_groups_group_id_bd11a704_fk_auth_group_id` (`group_id`),
  CONSTRAINT `accounts_user_groups_group_id_bd11a704_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`),
  CONSTRAINT `accounts_user_groups_user_id_52b62117_fk_accounts_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE IF NOT EXISTS `users_user_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `accounts_user_user_permi_user_id_permission_id_2ab516c2_uniq` (`user_id`,`permission_id`),
  KEY `accounts_user_user_p_permission_id_113bb443_fk_auth_perm` (`permission_id`),
  CONSTRAINT `accounts_user_user_p_permission_id_113bb443_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `accounts_user_user_p_user_id_e4f0a161_fk_accounts_` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;


-- -------------------------------------------------------------------------------------
-- Views: lost and found reports share the items table; these show each kind on its own
-- -------------------------------------------------------------------------------------

CREATE OR REPLACE SQL SECURITY INVOKER VIEW `lost_items` AS
SELECT
    i.id            AS item_id,
    i.reporter_id   AS user_id,
    u.full_name     AS reporter_name,
    u.email         AS reporter_email,
    i.title         AS item_name,
    i.category_id,
    c.name          AS category_name,
    i.description,
    i.location_id,
    l.name          AS location_name,
    i.date          AS lost_date,
    i.identifying_features,
    i.status,
    i.created_at,
    i.updated_at
FROM items i
JOIN categories c ON c.id = i.category_id
JOIN locations  l ON l.id = i.location_id
JOIN users      u ON u.id = i.reporter_id
WHERE i.item_type = 'lost';

CREATE OR REPLACE SQL SECURITY INVOKER VIEW `found_items` AS
SELECT
    i.id            AS item_id,
    i.reporter_id   AS user_id,
    u.full_name     AS reporter_name,
    u.email         AS reporter_email,
    i.title         AS item_name,
    i.category_id,
    c.name          AS category_name,
    i.description,
    i.location_id,
    l.name          AS location_name,
    i.date          AS found_date,
    i.identifying_features,
    i.status,
    i.created_at,
    i.updated_at
FROM items i
JOIN categories c ON c.id = i.category_id
JOIN locations  l ON l.id = i.location_id
JOIN users      u ON u.id = i.reporter_id
WHERE i.item_type = 'found';

-- -------------------------------------------------------------------------------------
-- Starting data: default categories, starter locations and the Django migrations already applied
-- -------------------------------------------------------------------------------------

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

/*!40000 ALTER TABLE `django_migrations` DISABLE KEYS */;
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (1,'contenttypes','0001_initial','2026-12-08 18:24:53.068372');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (2,'contenttypes','0002_remove_content_type_name','2026-12-08 18:24:53.254002');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (3,'auth','0001_initial','2026-12-08 18:24:53.830622');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (4,'auth','0002_alter_permission_name_max_length','2026-12-08 18:24:53.947432');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (5,'auth','0003_alter_user_email_max_length','2026-12-08 18:24:53.956459');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (6,'auth','0004_alter_user_username_opts','2026-12-08 18:24:53.966192');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (7,'auth','0005_alter_user_last_login_null','2026-12-08 18:24:53.975451');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (8,'auth','0006_require_contenttypes_0002','2026-12-08 18:24:53.980796');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (9,'auth','0007_alter_validators_add_error_messages','2026-12-08 18:24:53.991681');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (10,'auth','0008_alter_user_username_max_length','2026-12-08 18:24:54.003553');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (11,'auth','0009_alter_user_last_name_max_length','2026-12-08 18:24:54.014618');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (12,'auth','0010_alter_group_name_max_length','2026-12-08 18:24:54.035826');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (13,'auth','0011_update_proxy_permissions','2026-12-08 18:24:54.047550');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (14,'auth','0012_alter_user_first_name_max_length','2026-12-08 18:24:54.056285');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (15,'accounts','0001_initial','2026-12-08 18:24:54.614380');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (16,'accounts','0002_user_email_verified','2026-12-08 18:24:54.729458');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (17,'accounts','0003_user_date_joined','2026-12-08 18:24:54.840768');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (18,'accounts','0004_user_profile_role_users_table','2026-12-08 18:24:55.651504');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (19,'admin','0001_initial','2026-12-08 18:24:55.907233');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (20,'admin','0002_logentry_remove_auto_add','2026-12-08 18:24:55.919388');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (21,'admin','0003_logentry_add_action_flag_choices','2026-12-08 18:24:55.932656');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (22,'audit','0001_initial','2026-12-08 18:24:56.152366');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (23,'authtoken','0001_initial','2026-12-08 18:24:56.319374');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (24,'authtoken','0002_auto_20160226_1747','2026-12-08 18:24:56.349975');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (25,'authtoken','0003_tokenproxy','2026-12-08 18:24:56.355140');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (26,'authtoken','0004_alter_tokenproxy_options','2026-12-08 18:24:56.361624');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (27,'items','0001_initial','2026-12-08 18:24:57.061744');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (28,'items','0002_alter_itemphoto_image','2026-12-08 18:24:57.075991');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (29,'items','0003_items_schema_upgrade','2026-12-08 18:24:58.696157');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (30,'claims','0001_initial','2026-12-08 18:24:59.268259');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (31,'claims','0002_alter_claim_proof_photo','2026-12-08 18:24:59.296802');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (32,'claims','0003_claims_returns_notifications','2026-12-08 18:25:01.562474');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (33,'items','0004_default_categories','2026-12-08 18:25:01.609468');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (34,'items','0005_lost_found_views','2026-12-08 18:25:23.735831');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (35,'sessions','0001_initial','2026-12-08 18:25:23.866782');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (36,'items','0006_views_sql_security_invoker','2026-12-08 18:55:32.171315');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (37,'accounts','0005_remove_user_email_verified','2026-12-09 13:20:00.000000');
INSERT IGNORE INTO `django_migrations` (`id`, `app`, `name`, `applied`) VALUES (38,'items','0007_default_locations','2026-12-09 16:45:25.000000');
/*!40000 ALTER TABLE `django_migrations` ENABLE KEYS */;

/*!40000 ALTER TABLE `categories` DISABLE KEYS */;
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (1,'Electronics','2026-12-08 18:25:01.590928','2026-12-08 18:25:01.590958');
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (2,'Bags','2026-12-08 18:25:01.592779','2026-12-08 18:25:01.592810');
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (3,'Documents','2026-12-08 18:25:01.595699','2026-12-08 18:25:01.595750');
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (4,'Books','2026-12-08 18:25:01.597631','2026-12-08 18:25:01.597659');
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (5,'Accessories','2026-12-08 18:25:01.599248','2026-12-08 18:25:01.599269');
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (6,'Clothing','2026-12-08 18:25:01.600659','2026-12-08 18:25:01.600681');
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (7,'Keys','2026-12-08 18:25:01.602595','2026-12-08 18:25:01.602634');
INSERT IGNORE INTO `categories` (`id`, `name`, `created_at`, `updated_at`) VALUES (8,'Other','2026-12-08 18:25:01.604488','2026-12-08 18:25:01.604518');
/*!40000 ALTER TABLE `categories` ENABLE KEYS */;

-- Starter campus locations (migration items/0007). Rename, add or delete them in the admin panel.
/*!40000 ALTER TABLE `locations` DISABLE KEYS */;
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (1,'Main Library','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (2,'Cafeteria','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (3,'Main Gate','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (4,'Auditorium','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (5,'Mosque','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (6,'Sports Complex','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (7,'Parking Area','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
INSERT IGNORE INTO `locations` (`id`, `name`, `created_at`, `updated_at`) VALUES (8,'Other','2026-12-09 16:45:25.000000','2026-12-09 16:45:25.000000');
/*!40000 ALTER TABLE `locations` ENABLE KEYS */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;
