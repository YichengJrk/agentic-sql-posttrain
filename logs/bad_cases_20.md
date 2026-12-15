# 20 条随机错题（seed=0），请逐条自己归因

## #1  idx=103  db=car_1  脚本粗标=exec_error
**问题**：Which distinct car models are the produced after 1980?

**Schema**：
```
continents(ContId, Continent)
countries(CountryId, CountryName, Continent)
car_makers(Id, Maker, FullName, Country)
model_list(ModelId, Maker, Model)
car_names(MakeId, Model, Make)
cars_data(Id, MPG, Cylinders, Edispl, Horsepower, Weight, Accelerate, Year)
```
**标准答案 SQL**：
```sql
SELECT DISTINCT T1.model FROM MODEL_LIST AS T1 JOIN CAR_NAMES AS T2 ON T1.model  =  T2.model JOIN CARS_DATA AS T3 ON T2.MakeId  =  T3.id WHERE T3.year  >  1980;
```
**模型 SQL**：
```sql
SELECT DISTINCT m.Model
FROM car_names m
WHERE m.Year > 1980
```
- 标准答案结果：[('plymouth',), ('buick',), ('dodge',)] ... 共 21 行
- 模型结果：None
- 报错：OperationalError: no such column: m.Year
- **归因**：幻觉
- **一句话原因**：car_names 表根本没有 Year 列（年份在 cars_data），模型凭空假设并漏连 cars_data。

---

## #2  idx=1020  db=singer  脚本粗标=exec_error
**问题**：Show distinct names of singers that have songs with sales more than 300000.

**Schema**：
```
singer(Singer_ID, Name, Birth_Year, Net_Worth_Millions, Citizenship)
song(Song_ID, Title, Singer_ID, Sales, Highest_Position)
```
**标准答案 SQL**：
```sql
SELECT DISTINCT T1.Name FROM singer AS T1 JOIN song AS T2 ON T1.Singer_ID  =  T2.Singer_ID WHERE T2.Sales  >  300000
```
**模型 SQL**：
```sql
SELECT DISTINCT s.Name
FROM singer s
JOIN song s ON s.Singer_ID = s.Singer_ID
WHERE s.Sales > 300000
```
- 标准答案结果：[('Liliane Bettencourt',), ('Christy Walton',), ('Iris Fontbona',)]（共 3 行）
- 模型结果：None
- 报错：OperationalError: ambiguous column name: s.Singer_ID
- **归因**：语法别名错
- **一句话原因**：表名、列名、JOIN 思路都对，但 singer 和 song 都起别名 s，SQLite 无法区分 s.Singer_ID。

---

## #3  idx=214  db=flight_2  脚本粗标=wrong_result
**问题**：Give the number of Jetblue Airways flights.

**Schema**：
```
airlines(uid, Airline, Abbreviation, Country)
airports(City, AirportCode, AirportName, Country, CountryAbbrev)
flights(Airline, FlightNo, SourceAirport, DestAirport)
```
**标准答案 SQL**：
```sql
SELECT count(*) FROM FLIGHTS AS T1 JOIN AIRLINES AS T2 ON T1.Airline  =  T2.uid WHERE T2.Airline = "JetBlue Airways"
```
**模型 SQL**：
```sql
SELECT COUNT(*) FROM flights WHERE Airline = 'Jetblue'
```
- 标准答案结果：[(100,)]（共 1 行）
- 模型结果：[(0,)]（共 1 行）
- 报错：None
- **归因**：JOIN错（兼 值不匹配）
- **一句话原因**：flights.Airline 存的是 airlines.uid，模型当成航司名直接比较 'Jetblue'，漏连 airlines 表，结果为 0。

---

## #4  idx=104  db=car_1  脚本粗标=exec_error
**问题**：What are the different models for the cards produced after 1980?

**Schema**：
```
continents(ContId, Continent)
countries(CountryId, CountryName, Continent)
car_makers(Id, Maker, FullName, Country)
model_list(ModelId, Maker, Model)
car_names(MakeId, Model, Make)
cars_data(Id, MPG, Cylinders, Edispl, Horsepower, Weight, Accelerate, Year)
```
**标准答案 SQL**：
```sql
SELECT DISTINCT T1.model FROM MODEL_LIST AS T1 JOIN CAR_NAMES AS T2 ON T1.model  =  T2.model JOIN CARS_DATA AS T3 ON T2.MakeId  =  T3.id WHERE T3.year  >  1980;
```
**模型 SQL**：
```sql
SELECT DISTINCT m.Model
FROM car_names c
JOIN model_list ml ON c.MakeId = ml.MakeId
WHERE c.Year > 1980
```
- 标准答案结果：[('plymouth',), ('buick',), ('dodge',)] ... 共 21 行
- 模型结果：None
- 报错：OperationalError: no such column: m.Model
- **归因**：幻觉（兼 语法别名错）
- **一句话原因**：model_list 没有 MakeId 列，c.Year 也不存在，SELECT 里还用了未定义的别名 m；和 #1 是同一类错误。

---

## #5  idx=501  db=battle_death  脚本粗标=wrong_result
**问题**：What are the distinct battle names which are between bulgarian commander 'Kaloyan' and latin commander 'Baldwin I'?

**Schema**：
```
battle(id, name, date, bulgarian_commander, latin_commander, result)
ship(lost_in_battle, id, name, tonnage, ship_type, location, disposition_of_ship)
death(caused_by_ship_id, id, note, killed, injured)
```
**标准答案 SQL**：
```sql
SELECT name FROM battle WHERE bulgarian_commander  =  'Kaloyan' AND latin_commander  =  'Baldwin I'
```
**模型 SQL**：
```sql
SELECT DISTINCT b.name
FROM battle b
JOIN ship s ON b.id = s.lost_in_battle
JOIN death d ON s.id = d.caused_by_ship_id
WHERE b.bulgarian_commander = 'Kaloyan'
AND b.latin_commander = 'Baldwin I'
```
- 标准答案结果：[('Battle of Adrianople',)]（共 1 行）
- 模型结果：[]（共 0 行）
- 报错：None
- **归因**：JOIN错（兼 过度JOIN）
- **一句话原因**：只需 battle 一张表，模型额外连了 ship 和 death，把没有沉船/死亡记录的战役全部过滤掉了。

---

## #6  idx=828  db=orchestra  脚本粗标=wrong_result
**问题**：What are the record companies of orchestras in descending order of years in which they were founded?

**Schema**：
```
conductor(Conductor_ID, Name, Age, Nationality, Year_of_Work)
orchestra(Orchestra_ID, Orchestra, Conductor_ID, Record_Company, Year_of_Founded, Major_Record_Format)
performance(Performance_ID, Orchestra_ID, Type, Date, Official_ratings_(millions), Weekly_rank, Share)
show(Show_ID, Performance_ID, If_first_show, Result, Attendance)
```
**标准答案 SQL**：
```sql
SELECT Record_Company FROM orchestra ORDER BY Year_of_Founded DESC
```
**模型 SQL**：
```sql
SELECT o.Orchestra, o.Year_of_Founded, o.Record_Company
FROM orchestra o
WHERE o.Year_of_Founded > 0
ORDER BY o.Year_of_Founded DESC
```
- 标准答案结果：[('Columbia Masterworks',), ('Philips',), ('Philips Classics Records',)] ... 共 12 行
- 模型结果：[('Columbia Symphony Orchestra', 2009.0, 'Columbia Masterworks'), ('Royal Concertgebouw Orchestra', 2008.0, 'Philips'), ('Kirov Orchestra', 2008.0, 'Philips Classics Records')] ... 共 12 行
- 报错：None
- **归因**：语义理解错
- **一句话原因**：只要 Record_Company 一列，模型多输出了 Orchestra 和 Year_of_Founded，还加了多余的 WHERE；排序方向是对的。

---

## #7  idx=470  db=wta_1  脚本粗标=wrong_result
**问题**：What are the first names of all players, and their average rankings?

**Schema**：
```
players(player_id, first_name, last_name, hand, birth_date, country_code)
matches(best_of, draw_size, loser_age, loser_entry, loser_hand, loser_ht, loser_id, loser_ioc, loser_name, loser_rank, loser_rank_points, loser_seed, match_num, minutes, round, score, surface, tourney_date, tourney_id, tourney_level, tourney_name, winner_age, winner_entry, winner_hand, winner_ht, winner_id, winner_ioc, winner_name, winner_rank, winner_rank_points, winner_seed, year)
rankings(ranking_date, ranking, player_id, ranking_points, tours)
```
**标准答案 SQL**：
```sql
SELECT avg(ranking) ,  T1.first_name FROM players AS T1 JOIN rankings AS T2 ON T1.player_id  =  T2.player_id GROUP BY T1.first_name
```
**模型 SQL**：
```sql
SELECT p.first_name, AVG(r.ranking) as avg_ranking
FROM players p
JOIN rankings r ON p.player_id = r.player_id
GROUP BY p.player_id, p.first_name
```
- 标准答案结果：[(1199.8235294117646, 'Aastha'), (1110.0434782608695, 'Abbi'), (808.4545454545455, 'Abbie')] ... 共 1580 行
- 模型结果：[('Mirjana', 186.76587795765877), ('Tamarine', 121.82273948075202), ('Katarina', 196.02280912364947)] ... 共 2775 行
- 报错：None
- **归因**：题目噪声
- **一句话原因**：标准答案按 first_name 分组，把同名的不同球员合并（1580 行）；模型按 player_id 分组（2775 行）反而更合理，题目本身有歧义。

---

## #8  idx=747  db=world_1  脚本粗标=exec_error
**问题**：Give the names of nations that speak both English and French.

**Schema**：
```
city(ID, Name, CountryCode, District, Population)
country(Code, Name, Continent, Region, SurfaceArea, IndepYear, Population, LifeExpectancy, GNP, GNPOld, LocalName, GovernmentForm, HeadOfState, Capital, Code2)
countrylanguage(CountryCode, Language, IsOfficial, Percentage)
```
**标准答案 SQL**：
```sql
SELECT T1.Name FROM country AS T1 JOIN countrylanguage AS T2 ON T1.Code  =  T2.CountryCode WHERE T2.Language  =  "English" INTERSECT SELECT T1.Name FROM country AS T1 JOIN countrylanguage AS T2 ON T1.Code  =  T2.CountryCode WHERE T2.Language  =  "French"
```
**模型 SQL**：
```sql
SELECT DISTINCT `Name`
FROM `country`
WHERE `Language` IN ('English', 'French')
```
- 标准答案结果：[('Canada',), ('Monaco',), ('Seychelles',)] ... 共 6 行
- 模型结果：None
- 报错：OperationalError: no such column: Language
- **归因**：幻觉（兼 语义理解错）
- **一句话原因**：Language 是 countrylanguage 的列，模型对 country 表直接用；而且题意是 English 和 French 都说，需要 INTERSECT/两次连接，模型用了 IN。

---

## #9  idx=344  db=cre_Doc_Template_Mgt  脚本粗标=exec_error
**问题**：Return the code of the template type that is most commonly used in documents.

**Schema**：
```
Ref_Template_Types(Template_Type_Code, Template_Type_Description)
Templates(Template_ID, Version_Number, Template_Type_Code, Date_Effective_From, Date_Effective_To, Template_Details)
Documents(Document_ID, Template_ID, Document_Name, Document_Description, Other_Details)
Paragraphs(Paragraph_ID, Document_ID, Paragraph_Text, Other_Details)
```
**标准答案 SQL**：
```sql
SELECT T1.template_type_code FROM Templates AS T1 JOIN Documents AS T2 ON T1.template_id  =  T2.template_id GROUP BY T1.template_type_code ORDER BY count(*) DESC LIMIT 1
```
**模型 SQL**：
```sql
SELECT DISTINCT r.Template_Type_Code
FROM Ref_Template_Types r
JOIN Templates t ON r.Template_Type_Code = t.Template_Type_Code
JOIN Documents d ON t.Template_Type_Code = d.Template_Type_Code
JOIN Paragraphs p ON d.Document_ID = p.Document_ID
GROUP BY r.Template_Type_Code
ORDER BY COUNT(*) DESC
LIMIT 1
```
- 标准答案结果：[('BK',)]（共 1 行）
- 模型结果：None
- 报错：OperationalError: no such column: d.Template_Type_Code
- **归因**：幻觉（兼 过度JOIN）
- **一句话原因**：Documents 没有 Template_Type_Code 列，正确连接应是 Templates.Template_ID = Documents.Template_ID；还多连了无关的 Paragraphs。

---

## #10  idx=996  db=dog_kennels  脚本粗标=wrong_result
**问题**：What are all the possible breed type and size type combinations?

**Schema**：
```
Breeds(breed_code, breed_name)
Charges(charge_id, charge_type, charge_amount)
Sizes(size_code, size_description)
Treatment_Types(treatment_type_code, treatment_type_description)
Owners(owner_id, first_name, last_name, street, city, state, zip_code, email_address, home_phone, cell_number)
Dogs(dog_id, owner_id, abandoned_yn, breed_code, size_code, name, age, date_of_birth, gender, weight, date_arrived, date_adopted, date_departed)
Professionals(professional_id, role_code, first_name, street, city, state, zip_code, last_name, email_address, home_phone, cell_number)
Treatments(treatment_id, dog_id, professional_id, treatment_type_code, date_of_treatment, cost_of_treatment)
```
**标准答案 SQL**：
```sql
SELECT DISTINCT breed_code ,  size_code FROM dogs
```
**模型 SQL**：
```sql
SELECT DISTINCT b.breed_code, s.size_code FROM `Breeds` b JOIN `Sizes` s ON b.breed_code = s.size_code
```
- 标准答案结果：[('ESK', 'LGE'), ('BUL', 'LGE'), ('BUL', 'MED')] ... 共 7 行
- 模型结果：[]（共 0 行）
- 报错：None
- **归因**：JOIN错
- **一句话原因**：Breeds 和 Sizes 之间没有外键，模型用 breed_code = size_code 连接，永远为空；答案只需查 dogs 表。

---

## #11  idx=373  db=cre_Doc_Template_Mgt  脚本粗标=exec_error
**问题**：What is the document id and name with greatest number of paragraphs?

**Schema**：
```
Ref_Template_Types(Template_Type_Code, Template_Type_Description)
Templates(Template_ID, Version_Number, Template_Type_Code, Date_Effective_From, Date_Effective_To, Template_Details)
Documents(Document_ID, Template_ID, Document_Name, Document_Description, Other_Details)
Paragraphs(Paragraph_ID, Document_ID, Paragraph_Text, Other_Details)
```
**标准答案 SQL**：
```sql
SELECT T1.document_id ,  T2.document_name FROM Paragraphs AS T1 JOIN Documents AS T2 ON T1.document_id  =  T2.document_id GROUP BY T1.document_id ORDER BY count(*) DESC LIMIT 1
```
**模型 SQL**：
```sql
SELECT DISTINCT D.Document_ID, D.Document_Name
FROM Documents D
GROUP BY D.Document_ID, D.Document_Name
ORDER BY COUNT(D.P) DESC
LIMIT 1
```
- 标准答案结果：[(2394, 'Customer reviews')]（共 1 行）
- 模型结果：None
- 报错：OperationalError: no such column: D.P
- **归因**：幻觉（兼 JOIN错）
- **一句话原因**：写出不存在的列 D.P，而且没有连 Paragraphs 表就想统计段落数。

---

## #12  idx=777  db=world_1  脚本粗标=exec_error
**问题**：What are the Asian countries which have a population larger than that of any country in Africa?

**Schema**：
```
city(ID, Name, CountryCode, District, Population)
country(Code, Name, Continent, Region, SurfaceArea, IndepYear, Population, LifeExpectancy, GNP, GNPOld, LocalName, GovernmentForm, HeadOfState, Capital, Code2)
countrylanguage(CountryCode, Language, IsOfficial, Percentage)
```
**标准答案 SQL**：
```sql
SELECT Name FROM country WHERE Continent  =  "Asia"  AND population  >  (SELECT min(population) FROM country WHERE Continent  =  "Africa")
```
**模型 SQL**：
```sql
SELECT c.Name, c.Population
FROM city c
JOIN countrylanguage cl ON c.CountryCode = cl.CountryCode
WHERE cl.Language IN ('Afrikaans', 'Arabic', 'Amharic', 'Armenian', 'Azerbaijani', 'Bosnian', 'Bulgarian', 'Catalan', 'Cherokee', 'Chinese', 'Croatian', 'Czech', 'Danish', 'Dutch', 'English', 'Estonian', 'Finnish', 'French', 'Georgian', 'Greek', 'Hebrew', 'Hindi', 'Hungarian', 'Icelandic', 'Indonesian', 'Italian', 'Japanese', 'Kannada', 'Kazakh', 'Khmer', 'Korean', 'Kyrgyz', 'Latvian', 'Lithuanian', 'Luxembourgish', 'Mongolian', 'Malayalam', 'Maltese', 'Marathi', 'Moldovan', 'Norwegian', 'Oromo', 'Persian', 'Polish', 'Portuguese', 'Romanian', 'Russian', 'Serbian', 'Sindhi', 'Slovenian', 'Somali', 'Spanish',
```
- 标准答案结果：[('Afghanistan',), ('United Arab Emirates',), ('Armenia',)] ... 共 51 行
- 模型结果：None
- 报错：OperationalError: incomplete input
- **归因**：输出截断（兼 幻觉）
- **一句话原因**：模型陷入罗列语言名称的复读，直到 max_new_tokens=256 截断，SQL 不完整；查询的表（city）本身也选错。

---

## #13  idx=270  db=employee_hire_evaluation  脚本粗标=wrong_result
**问题**：What are the manager name and district of the shop that sells the largest number of products?

**Schema**：
```
employee(Employee_ID, Name, Age, City)
shop(Shop_ID, Name, Location, District, Number_products, Manager_name)
hiring(Shop_ID, Employee_ID, Start_from, Is_full_time)
evaluation(Employee_ID, Year_awarded, Bonus)
```
**标准答案 SQL**：
```sql
SELECT manager_name ,  district FROM shop ORDER BY number_products DESC LIMIT 1
```
**模型 SQL**：
```sql
SELECT s.Name, s.District
FROM shop s
JOIN hiring h ON s.Shop_ID = h.Shop_ID
JOIN employee e ON h.Employee_ID = e.Employee_ID
GROUP BY s.Shop_ID, s.Name, s.District
ORDER BY COUNT(*) DESC
LIMIT 1
```
- 标准答案结果：[('Ilkka Mäkelä', 'Lahden Stadion')]（共 1 行）
- 模型结果：[('FC Haka', 'Tehtaan kenttä')]（共 1 行）
- 报错：None
- **归因**：语义理解错（兼 过度JOIN）
- **一句话原因**：把‘产品数最多’理解成‘雇员数最多’，多连了 hiring 和 employee；输出的是 Name 而不是 Manager_name，没用 Number_products。

---

## #14  idx=714  db=world_1  脚本粗标=exec_error
**问题**：What are the population and life expectancies in Brazil?

**Schema**：
```
city(ID, Name, CountryCode, District, Population)
country(Code, Name, Continent, Region, SurfaceArea, IndepYear, Population, LifeExpectancy, GNP, GNPOld, LocalName, GovernmentForm, HeadOfState, Capital, Code2)
countrylanguage(CountryCode, Language, IsOfficial, Percentage)
```
**标准答案 SQL**：
```sql
SELECT Population ,  LifeExpectancy FROM country WHERE Name  =  "Brazil"
```
**模型 SQL**：
```sql
SELECT `city`.`Population`, `city`.`LifeExpectancy`
FROM `city`
WHERE `city`.`CountryCode` = 'BR'
```
- 标准答案结果：[(170115000, 62.9)]（共 1 行）
- 模型结果：None
- 报错：OperationalError: no such column: city.LifeExpectancy
- **归因**：幻觉
- **一句话原因**：LifeExpectancy 属于 country 表，模型在 city 表上查，并且猜了国家代码 'BR'。

---

## #15  idx=80  db=pets_1  脚本粗标=wrong_result
**问题**：For students who have pets , how many pets does each student have ? list their ids instead of names .

**Schema**：
```
Student(StuID, LName, Fname, Age, Sex, Major, Advisor, city_code)
Has_Pet(StuID, PetID)
Pets(PetID, PetType, pet_age, weight)
```
**标准答案 SQL**：
```sql
select count(*) ,  t1.stuid from student as t1 join has_pet as t2 on t1.stuid  =  t2.stuid group by t1.stuid
```
**模型 SQL**：
```sql
SELECT S.StuID, S.LName, S.Fname, S.Age, S.Sex, S.Major, S.Advisor, S.city_code, H.PetID FROM Student S LEFT JOIN Has_Pet H ON S.StuID = H.StuID GROUP BY S.StuID, S.LName, S.Fname, S.Age, S.Sex, S.Major, S.Advisor, S.city_code
```
- 标准答案结果：[(1, 1001), (2, 1002)]（共 2 行）
- 模型结果：[(1001, 'Smith', 'Linda', 18, 'F', 600, 1121, 'BAL', 2001), (1002, 'Kim', 'Tracy', 19, 'F', 600, 7712, 'HKG', 2002), (1003, 'Jones', 'Shiela', 21, 'F', 600, 7792, 'WAS', None)] ... 共 34 行
- 报错：None
- **归因**：聚合分组错
- **一句话原因**：题目要‘每个学生的宠物数’，模型没有 COUNT，反而输出学生全部列，还用了 LEFT JOIN 导致 34 行。

---

## #16  idx=718  db=world_1  脚本粗标=wrong_result
**问题**：What is the average expected life expectancy for countries in the region of Central Africa?

**Schema**：
```
city(ID, Name, CountryCode, District, Population)
country(Code, Name, Continent, Region, SurfaceArea, IndepYear, Population, LifeExpectancy, GNP, GNPOld, LocalName, GovernmentForm, HeadOfState, Capital, Code2)
countrylanguage(CountryCode, Language, IsOfficial, Percentage)
```
**标准答案 SQL**：
```sql
SELECT avg(LifeExpectancy) FROM country WHERE Region  =  "Central Africa"
```
**模型 SQL**：
```sql
SELECT AVG(Country.LifeExpectancy) AS AvgLifeExpectancy
FROM country
JOIN countrylanguage ON Country.Code = countrylanguage.CountryCode
WHERE Country.Region IN ('Central Africa')
```
- 标准答案结果：[(50.31111111111111,)]（共 1 行）
- 模型结果：[(48.39454545454545,)]（共 1 行）
- 报错：None
- **归因**：JOIN错（兼 过度JOIN）
- **一句话原因**：只查 country 就行，多连 countrylanguage 让每个国家按语言数重复计数，平均值偏到 48.4（正确 50.3）。

---

## #17  idx=686  db=poker_player  脚本粗标=wrong_result
**问题**：Count the number of different nationalities.

**Schema**：
```
poker_player(Poker_Player_ID, People_ID, Final_Table_Made, Best_Finish, Money_Rank, Earnings)
people(People_ID, Nationality, Name, Birth_Date, Height)
```
**标准答案 SQL**：
```sql
SELECT count(DISTINCT Nationality) FROM people
```
**模型 SQL**：
```sql
SELECT COUNT(DISTINCT p.People_ID) as Count_Nationalities FROM "poker_player" p JOIN "people" ON p.People_ID = p.People_ID
```
- 标准答案结果：[(2,)]（共 1 行）
- 模型结果：[(5,)]（共 1 行）
- 报错：None
- **归因**：语义理解错（兼 语法别名错）
- **一句话原因**：‘不同国籍的数量’应数 Nationality，模型数了 People_ID；JOIN 条件也写成 p.People_ID = p.People_ID（自己连自己），恒真。

---

## #18  idx=223  db=flight_2  脚本粗标=exec_error  ⚠️ gold 结果为空，可能是题目噪声
**问题**：Which city has most number of departing flights?

**Schema**：
```
airlines(uid, Airline, Abbreviation, Country)
airports(City, AirportCode, AirportName, Country, CountryAbbrev)
flights(Airline, FlightNo, SourceAirport, DestAirport)
```
**标准答案 SQL**：
```sql
SELECT T1.City FROM AIRPORTS AS T1 JOIN FLIGHTS AS T2 ON T1.AirportCode  =  T2.SourceAirport GROUP BY T1.City ORDER BY count(*) DESC LIMIT 1
```
**模型 SQL**：
```sql
SELECT DISTINCT cities.city, COUNT(f.FlightNo) as flight_count
FROM flights f
JOIN airports a ON f.SourceAirport = a.AirportCode
GROUP BY cities.city
ORDER BY flight_count DESC
LIMIT 1
```
- 标准答案结果：[]（共 0 行）
- 模型结果：None
- 报错：OperationalError: no such column: cities.city
- **归因**：幻觉（兼 题目噪声）
- **一句话原因**：凭空写出不存在的表 cities；另外该库 flights 表为空，标准答案结果为空，即使写对也没有区分度。

---

## #19  idx=6  db=concert_singer  脚本粗标=exec_error
**问题**：Show the name and the release year of the song by the youngest singer.

**Schema**：
```
stadium(Stadium_ID, Location, Name, Capacity, Highest, Lowest, Average)
singer(Singer_ID, Name, Country, Song_Name, Song_release_year, Age, Is_male)
concert(concert_ID, concert_Name, Theme, Stadium_ID, Year)
singer_in_concert(concert_ID, Singer_ID)
```
**标准答案 SQL**：
```sql
SELECT song_name ,  song_release_year FROM singer ORDER BY age LIMIT 1
```
**模型 SQL**：
```sql
SELECT s.Name, s.Song_release_year
FROM singer s
JOIN singer_in_concert ci ON s.Singer_ID = ci.Singer_ID
JOIN concert c ON ci.concert_ID = c.concert_ID
WHERE s.Age = (SELECT MIN(singer.Age) FROM singer s2)
ORDER BY s.Age DESC
LIMIT 1
```
- 标准答案结果：[('Love', '2016')]（共 1 行）
- 模型结果：None
- 报错：OperationalError: no such column: singer.Age
- **归因**：语法别名错（兼 过度JOIN）
- **一句话原因**：子查询给 singer 起了别名 s2 却写 singer.Age，引用失败；另外应输出 Song_Name 而不是 Name，还多连了 concert 相关表。

---

## #20  idx=677  db=poker_player  脚本粗标=exec_error
**问题**：What are the nationalities that are shared by at least two people?

**Schema**：
```
poker_player(Poker_Player_ID, People_ID, Final_Table_Made, Best_Finish, Money_Rank, Earnings)
people(People_ID, Nationality, Name, Birth_Date, Height)
```
**标准答案 SQL**：
```sql
SELECT Nationality FROM people GROUP BY Nationality HAVING COUNT(*)  >=  2
```
**模型 SQL**：
```sql
SELECT DISTINCT p.People_ID, p.Nationality
FROM poker_player p
JOIN people p2 ON p.People_ID = p2.People_ID
GROUP BY p.People_ID, p2.Nationality
HAVING COUNT(DISTINCT p2.People_ID) >= 2
```
- 标准答案结果：[('Russia',)]（共 1 行）
- 模型结果：None
- 报错：OperationalError: no such column: p.Nationality
- **归因**：幻觉
- **一句话原因**：Nationality 在 people 表，模型写成 p.Nationality（p 是 poker_player）；和 #563 的列放错表是同一类。

---

## 汇总

| 类别 | 条数 | 占比 |
| :-- | :-: | :-: |
| 幻觉 | 8 | 40% |
| JOIN错 | 4 | 20% |
| 语义理解错 | 3 | 15% |
| 语法别名错 | 2 | 10% |
| 题目噪声 | 1 | 5% |
| 输出截断 | 1 | 5% |
| 聚合分组错 | 1 | 5% |