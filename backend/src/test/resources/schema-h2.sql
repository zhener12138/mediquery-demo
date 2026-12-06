-- ============================================================
-- MediQuery 测试用 schema（H2 · MODE=MySQL）
--
-- 为什么需要这个文件：
--   src/main/resources/db/migration/ 下的 Flyway 脚本是给 MySQL 8 用的，里面用了
--   ENGINE=InnoDB / CHARSET / COLLATE / 表级 COMMENT / FULLTEXT … WITH PARSER ngram
--   这些 H2 都不认，直接在测试里执行会失败。
--   所以 application-test.yml 里 spring.flyway.enabled: false，测试走这个文件。
--
-- 维护约定：
--   本文件必须与「Flyway 迁移累加之后」的表名、字段名保持一致。
--   SchemaDriftTest 会在每次 mvn test 时拼接 db/migration/*.sql（含 ALTER 解析），
--   再与本文件比对表名与字段名，漏改会直接让测试变红，不靠人记。
--
-- 刻意省略的东西（测试不依赖，且 H2 无对应能力）：
--   · FULLTEXT KEY … WITH PARSER ngram —— 全文索引是 MySQL 专有能力
--   · ON UPDATE CURRENT_TIMESTAMP —— updateTime 由 MyMetaObjectHandler 写入
--   · ENGINE / CHARSET / COLLATE / COMMENT
-- 顺带也就说明了：跑在 H2 上的测试无法验证全文检索与 MySQL 方言。
-- MySQL 侧的兜底是「在空库上真跑一次 Flyway」，这个动作只能人手做，
-- 见 backend/README.md 的「数据库迁移」一节。
-- ============================================================

DROP TABLE IF EXISTS `sys_user`;
CREATE TABLE `sys_user` (
    `id`          INT          NOT NULL AUTO_INCREMENT,
    `username`    VARCHAR(50)  NOT NULL,
    `password`    VARCHAR(200) NOT NULL,
    `real_name`   VARCHAR(50)  DEFAULT NULL,
    `age`         INT          DEFAULT NULL,
    `sex`         VARCHAR(5)   DEFAULT NULL,
    `email`       VARCHAR(100) DEFAULT NULL,
    `phone`       VARCHAR(20)  DEFAULT NULL,
    `avatar_url`  VARCHAR(500) DEFAULT NULL,
    `role_status` TINYINT      NOT NULL DEFAULT 0,
    `status`      TINYINT      NOT NULL DEFAULT 1,
    `deleted`     TINYINT      NOT NULL DEFAULT 0,
    `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    `update_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_username` UNIQUE (`username`),
    CONSTRAINT `uk_email` UNIQUE (`email`),
    CONSTRAINT `uk_phone` UNIQUE (`phone`)
);

DROP TABLE IF EXISTS `illness_category`;
CREATE TABLE `illness_category` (
    `id`          INT          NOT NULL AUTO_INCREMENT,
    `name`        VARCHAR(100) NOT NULL,
    `info`        TEXT         DEFAULT NULL,
    `sort_order`  INT          DEFAULT 0,
    `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    `update_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
);

DROP TABLE IF EXISTS `symptom`;
CREATE TABLE `symptom` (
    `id`          INT          NOT NULL AUTO_INCREMENT,
    `name`        VARCHAR(100) NOT NULL,
    `body_part`   VARCHAR(50)  DEFAULT NULL,
    `category`    VARCHAR(50)  DEFAULT NULL,
    `description` VARCHAR(500) DEFAULT NULL,
    `status`      TINYINT      NOT NULL DEFAULT 1,
    `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    `update_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_symptom_name` UNIQUE (`name`)
);
CREATE INDEX `idx_symptom_body_part` ON `symptom` (`body_part`);
CREATE INDEX `idx_symptom_category` ON `symptom` (`category`);

DROP TABLE IF EXISTS `symptom_alias`;
CREATE TABLE `symptom_alias` (
    `id`          INT           NOT NULL AUTO_INCREMENT,
    `symptom_id`  INT           NOT NULL,
    `alias`       VARCHAR(100)  NOT NULL,
    `weight`      DECIMAL(3,2)  NOT NULL DEFAULT 1.00,
    `create_time` DATETIME      DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_alias` UNIQUE (`alias`)
);
CREATE INDEX `idx_alias_symptom` ON `symptom_alias` (`symptom_id`);

DROP TABLE IF EXISTS `illness`;
CREATE TABLE `illness` (
    `id`              INT          NOT NULL AUTO_INCREMENT,
    `category_id`     INT          NOT NULL,
    `name`            VARCHAR(200) NOT NULL,
    `cause`           TEXT         DEFAULT NULL,
    `symptom`         TEXT         DEFAULT NULL,
    `special_symptom` TEXT         DEFAULT NULL,
    `view_count`      INT          DEFAULT 0,
    `status`          TINYINT      NOT NULL DEFAULT 1,
    `data_source`     VARCHAR(16)  NOT NULL DEFAULT 'curated',
    `deleted`         TINYINT      NOT NULL DEFAULT 0,
    `create_time`     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    `update_time`     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
);
CREATE INDEX `idx_category_id` ON `illness` (`category_id`);
CREATE INDEX `idx_illness_source` ON `illness` (`data_source`);

DROP TABLE IF EXISTS `disease_symptom`;
CREATE TABLE `disease_symptom` (
    `id`          INT          NOT NULL AUTO_INCREMENT,
    `illness_id`  INT          NOT NULL,
    `symptom_id`  INT          NOT NULL,
    `weight`      DECIMAL(3,2) NOT NULL DEFAULT 1.00,
    `is_cardinal` TINYINT      NOT NULL DEFAULT 0,
    `is_red_flag` TINYINT      NOT NULL DEFAULT 0,
    `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_disease_symptom` UNIQUE (`illness_id`, `symptom_id`)
);
CREATE INDEX `idx_ds_symptom` ON `disease_symptom` (`symptom_id`);
CREATE INDEX `idx_ds_illness` ON `disease_symptom` (`illness_id`);

DROP TABLE IF EXISTS `disease_department`;
CREATE TABLE `disease_department` (
    `id`          INT          NOT NULL AUTO_INCREMENT,
    `illness_id`  INT          NOT NULL,
    `department`  VARCHAR(50)  NOT NULL,
    `priority`    INT          NOT NULL DEFAULT 1,
    `reason`      VARCHAR(200) DEFAULT NULL,
    `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    CONSTRAINT `uk_disease_department` UNIQUE (`illness_id`, `department`)
);
CREATE INDEX `idx_dd_illness` ON `disease_department` (`illness_id`);
CREATE INDEX `idx_dd_department` ON `disease_department` (`department`);

DROP TABLE IF EXISTS `medicine`;
CREATE TABLE `medicine` (
    `id`               INT           NOT NULL AUTO_INCREMENT,
    `name`             VARCHAR(200)  NOT NULL,
    `keyword`          VARCHAR(500)  DEFAULT NULL,
    `effect`           TEXT          DEFAULT NULL,
    `brand`            VARCHAR(200)  DEFAULT NULL,
    `manufacturer`     VARCHAR(200)  DEFAULT NULL,
    `interaction`      TEXT          DEFAULT NULL,
    `contraindication` TEXT          DEFAULT NULL,
    `usage_dosage`     TEXT          DEFAULT NULL,
    `type`             TINYINT       DEFAULT 0,
    `price`            DECIMAL(10,2) DEFAULT NULL,
    `image_url`        VARCHAR(500)  DEFAULT NULL,
    `status`           TINYINT       NOT NULL DEFAULT 1,
    `deleted`          TINYINT       NOT NULL DEFAULT 0,
    `create_time`      DATETIME      DEFAULT CURRENT_TIMESTAMP,
    `update_time`      DATETIME      DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
);

DROP TABLE IF EXISTS `illness_medicine_rel`;
CREATE TABLE `illness_medicine_rel` (
    `id`                INT          NOT NULL AUTO_INCREMENT,
    `illness_id`        INT          NOT NULL,
    `medicine_id`       INT          NOT NULL,
    `indication`        VARCHAR(500) DEFAULT NULL,
    `line_of_treatment` TINYINT      NOT NULL DEFAULT 0,
    `evidence_level`    TINYINT      NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`)
);
CREATE INDEX `idx_illness_id` ON `illness_medicine_rel` (`illness_id`);
CREATE INDEX `idx_medicine_id` ON `illness_medicine_rel` (`medicine_id`);

DROP TABLE IF EXISTS `ai_chat_record`;
CREATE TABLE `ai_chat_record` (
    `id`          INT         NOT NULL AUTO_INCREMENT,
    `user_id`     INT         NOT NULL,
    `session_id`  VARCHAR(36) NOT NULL,
    `role`        VARCHAR(10) NOT NULL,
    `content`     TEXT        NOT NULL,
    `create_time` DATETIME    DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
);
CREATE INDEX `idx_user_session` ON `ai_chat_record` (`user_id`, `session_id`);

DROP TABLE IF EXISTS `consultation`;
CREATE TABLE `consultation` (
    `id`              INT          NOT NULL AUTO_INCREMENT,
    `patient_id`      INT          NOT NULL,
    `session_id`      VARCHAR(36)  NOT NULL,
    `chief_complaint` VARCHAR(500) NOT NULL,
    -- 问诊信息卡（1.1 结构化采集）：可填可不填，模型拿不到就自己去问
    `duration_desc`   VARCHAR(100) DEFAULT NULL,
    `severity_scale`  TINYINT      DEFAULT NULL,
    `history_flags`   VARCHAR(500) DEFAULT NULL,
    `onset_type`      VARCHAR(20)  DEFAULT NULL,
    `status`          TINYINT      DEFAULT 0 NOT NULL,
    `severity`        TINYINT      DEFAULT 0 NOT NULL,
    `summary_status`  TINYINT      DEFAULT 0 NOT NULL,
    `ai_summary`      TEXT         DEFAULT NULL,
    `conclusion`      TEXT         DEFAULT NULL,
    `last_active_at`  DATETIME     NOT NULL,
    `closed_at`       DATETIME     DEFAULT NULL,
    `version`         INT          DEFAULT 0 NOT NULL,
    `create_time`     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    `update_time`     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
);
CREATE UNIQUE INDEX `uk_session` ON `consultation` (`session_id`);
CREATE INDEX `idx_patient_status` ON `consultation` (`patient_id`, `status`);
CREATE INDEX `idx_status_active` ON `consultation` (`status`, `last_active_at`);

DROP TABLE IF EXISTS `sys_operation_log`;
CREATE TABLE `sys_operation_log` (
    `id`          INT          NOT NULL AUTO_INCREMENT,
    `user_id`     INT          DEFAULT NULL,
    `username`    VARCHAR(100) DEFAULT NULL,
    `module`      VARCHAR(50)  DEFAULT NULL,
    `action`      VARCHAR(50)  DEFAULT NULL,
    `target`      VARCHAR(200) DEFAULT NULL,
    `ip_address`  VARCHAR(50)  DEFAULT NULL,
    `create_time` DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
);
CREATE INDEX `idx_operation_log_user_id` ON `sys_operation_log` (`user_id`);
CREATE INDEX `idx_operation_log_create_time` ON `sys_operation_log` (`create_time`);
