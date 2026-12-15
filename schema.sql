-- LinkedIn dashboard: tables and views
-- Run in MySQL Workbench against the linkedin_analytics database.

CREATE DATABASE IF NOT EXISTS linkedin_analytics;
USE linkedin_analytics;

-- ---- Chapter 3.1: tables (daily, posts) ------------------------------------
CREATE TABLE IF NOT EXISTS daily (
    `date` DATE PRIMARY KEY,
    impressions INT UNSIGNED NOT NULL,
    engagements INT UNSIGNED NOT NULL,
    new_followers INT NOT NULL,
    total_followers INT NULL
);

DESCRIBE daily;


CREATE TABLE IF NOT EXISTS posts (
  post_url VARCHAR(255) NOT NULL,
  post_publish_date DATE NOT NULL,
  post_type VARCHAR(25) NOT NULL,
  impressions INT NOT NULL,
  impressions_in_network DECIMAL(5,4) NULL,
  impressions_out_of_network DECIMAL(5,4) NULL,
  members_reached INT NOT NULL,
  views INT NULL,
  watch_time INT NULL,
  avg_watch_time INT NULL,
  followers_gained INT NOT NULL,
  profile_viewers INT NOT NULL,
  reactions INT NOT NULL,
  comments INT NOT NULL,
  reposts INT NOT NULL,
  saves INT NOT NULL,
  sends INT NOT NULL,
  custom_button_engagements INT NOT NULL,
  snapshot_date DATE NOT NULL,
  PRIMARY KEY (post_url, snapshot_date)  
);

DESCRIBE posts;


INSERT INTO posts (post_url, post_publish_date, post_type, impressions, members_reached, followers_gained, profile_viewers, reactions, comments, reposts, saves, sends, custom_button_engagements, snapshot_date)
VALUES ('https://test', '2026-12-09', 'image', 10, 3, 100, 99, 10, 50, 4, 3, 3, 4, '2026-12-09');


DELETE FROM posts WHERE post_url = 'https://test';


INSERT INTO daily (`date`, impressions, engagements, new_followers, total_followers)
VALUES ('2025-12-10', 99, 1, 15, NULL), ('2025-12-11', 18, 0, 0, NULL) AS new
ON DUPLICATE KEY UPDATE
new_followers = new.new_followers,
impressions = new.impressions,
engagements = new.engagements,
total_followers = new.total_followers;


CREATE OR REPLACE VIEW v_daily AS
SELECT *, 
       engagements / NULLIF(impressions, 0) AS engagement_rate
FROM daily;


SELECT *
FROM v_daily;


CREATE OR REPLACE VIEW v_posts_latest AS
SELECT p.*,
       (p.reposts + p.comments + p.reactions) AS total_engagements,
       (p.reposts + p.comments + p.reactions) / NULLIF(p.impressions, 0) AS engagement_rate
FROM posts AS p
JOIN(
  SELECT post_url, MAX(snapshot_date) AS latest
  FROM posts
  GROUP BY post_url
) AS m
ON p.post_url = m.post_url
AND p.snapshot_date = m.latest;


----- impressions by month ------
SELECT SUM(impressions) AS monthly_impressions, DATE_FORMAT(`date`, '%Y-%m') AS month
FROM daily
GROUP BY month
ORDER BY month DESC;

----- best single day -----
SELECT `date`, impressions
FROM daily
ORDER BY impressions DESC
LIMIT 1;


----- best month for new followers -----
SELECT DATE_FORMAT(`date`, '%Y-%m') AS month, SUM(new_followers) AS monthly_new_followers
FROM daily
GROUP BY month
ORDER BY monthly_new_followers DESC
LIMIT 1;

