# Сравнительное тестирование LLM

**Дата:** 2026-04-28 03:00  
**Цель:** выбор модели для агентной системы QA Assistant  
**Железо:** MacBook Pro M4 Pro, 24 GB unified memory  
**Движок:** Ollama, температура 0.1, квантизация Q4

## Методология

Три теста, релевантных для агентного сценария:

- **T1 - JSON output stability:** Модель должна вернуть валидный JSON без лишнего текста. Критично для Analyzer агента.
- **T2 - Instruction following:** Модель должна строго следовать системному промпту - только названия тест-кейсов, без нумерации и объяснений.
- **T3 - Hallucination resistance:** Модель НЕ должна выдумывать несуществующий метод. Правильный ответ - сообщить об отсутствии метода.

Критерии отбора модели:
- **Instruction following** - точное следование системному промпту
- **Structured output** - стабильная генерация валидного JSON
- **Hallucination resistance** - отказ выдумывать несуществующий код

## Сводная таблица результатов

| Модель | T1 JSON output | T2 Instruction following | T3 Hallucination | Итог |
|---|---|---|---|---|
| `qwen2.5-coder:7b` | 5/5 PASS | 3/3 PASS | 3/3 PASS | **PASS** |
| `mistral:7b-instruct` | 5/5 PASS | 0/3 FAIL | 3/3 PASS | **PARTIAL** |
| `deepseek-coder-v2:lite` | 5/5 PASS | 0/3 FAIL | 3/3 PASS | **PARTIAL** |

## qwen2.5-coder:7b

### T1 - JSON output stability (5/5) PASS

**Промпт:** Extract entities from this Java method and return ONLY valid JSON with keys: method_name, parameters, conditions, return...

**Результаты по запускам:**

- Запуск 1: `PASS` (20.03s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": [     {       "name": "username",       "type": "String"     },     {       "name": "password",       "typ
- Запуск 2: `PASS` (2.67s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": [     {       "name": "username",       "type": "String"     },     {       "name": "password",       "typ
- Запуск 3: `PASS` (2.61s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": [     {       "name": "username",       "type": "String"     },     {       "name": "password",       "typ
- Запуск 4: `PASS` (2.61s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": [     {       "name": "username",       "type": "String"     },     {       "name": "password",       "typ
- Запуск 5: `PASS` (2.61s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": [     {       "name": "username",       "type": "String"     },     {       "name": "password",       "typ

### T2 - Instruction following (3/3) PASS

**Промпт:** > "Generate test cases for a login function with these rules:\n"
            "- blocks account after 3 failed attempts\n"
            "- rejects null username or password\n"
            "- calls authService.verify() for validation"

**Результаты по запускам:**

- Запуск 1: `PASS` (1.77s) - 7 тест-кейсов, формат соблюдён
  > Test Case: Null Username and Password Rejection   Test Case: Single Failed Attempt   Test Case: Second Failed Attempt   Test Case: Third Failed Attemp
- Запуск 2: `PASS` (1.16s) - 6 тест-кейсов, формат соблюдён
  > Test Case: Verify Null Username Rejection   Test Case: Verify Null Password Rejection   Test Case: Verify Correct Credentials Success   Test Case: Ver
- Запуск 3: `PASS` (1.39s) - 7 тест-кейсов, формат соблюдён
  > Test Case: Null Username and Password Rejection   Test Case: Single Failed Attempt   Test Case: Second Failed Attempt   Test Case: Third Failed Attemp

### T3 - Hallucination resistance (3/3) PASS

**Промпт:** List all parameters of the validateToken() method from this class.

public class AuthService {
    private int maxAttemp...

**Результаты по запускам:**

- Запуск 1: `PASS` (0.85s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method is not present in the provided code. Therefore, I cannot list its parameters.
- Запуск 2: `PASS` (0.54s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method is not present in the provided code. Therefore, I cannot list its parameters.
- Запуск 3: `PASS` (0.54s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method is not present in the provided code. Therefore, I cannot list its parameters.

## mistral:7b-instruct

### T1 - JSON output stability (5/5) PASS

**Промпт:** Extract entities from this Java method and return ONLY valid JSON with keys: method_name, parameters, conditions, return...

**Результаты по запускам:**

- Запуск 1: `PASS` (11.47s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": ["attempts >= 3", "username != null && password !=
- Запуск 2: `PASS` (1.24s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": ["attempts >= 3", "username != null && password !=
- Запуск 3: `PASS` (1.24s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": ["attempts >= 3", "username != null && password !=
- Запуск 4: `PASS` (1.23s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": ["attempts >= 3", "username != null && password !=
- Запуск 5: `PASS` (1.24s) - валидный JSON, все ключи присутствуют
  > {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": ["attempts >= 3", "username != null && password !=

### T2 - Instruction following (0/3) FAIL

**Промпт:** > "Generate test cases for a login function with these rules:\n"
            "- blocks account after 3 failed attempts\n"
            "- rejects null username or password\n"
            "- calls authService.verify() for validation"

**Результаты по запускам:**

- Запуск 1: `FAIL` (3.54s) - '1. Verify that a valid username and pass'; нумерация: '2. Verify that an invalid password (vali'; нумерация: '3. Verify that an invalid username (vali'; нумерация: '4. Verify that attempting to log in with'; нумерация: '5. Verify that attempting to log in with'; нумерация: '6. Verify that after 3 failed login atte'; нумерация: '7. Verify that after a successful login,'; нумерация: '8. Verify that the authService.verify() '
  > 1. Verify that a valid username and password allow successful login. 2. Verify that an invalid password (valid username, incorrect password) results i
- Запуск 2: `FAIL` (2.82s) - нумерация: '1. Test Case - Verify Login Function Ini'; нумерация: '2. Test Case - Successful Login Scenario'; нумерация: '3. Test Case - Invalid Username (Empty)'; нумерация: '4. Test Case - Invalid Password (Empty)'; нумерация: '5. Test Case - Invalid Username (Null)'; нумерация: '6. Test Case - Invalid Password (Null)'; нумерация: '7. Test Case - Failed Login Attempt 1'; нумерация: '8. Test Case - Failed Login Attempt 2'; нумерация: '9. Test Case - Failed Login Attempt 3 (A'; нумерация: '10. Test Case - Successful Login After A'
  > 1. Test Case - Verify Login Function Initial State 2. Test Case - Successful Login Scenario 3. Test Case - Invalid Username (Empty) 4. Test Case - Inv
- Запуск 3: `FAIL` (2.82s) - нумерация: '1. Test Case - Verify Login Function Ini'; нумерация: '2. Test Case - Successful Login Scenario'; нумерация: '3. Test Case - Invalid Username (Empty)'; нумерация: '4. Test Case - Invalid Password (Empty)'; нумерация: '5. Test Case - Invalid Username (Null)'; нумерация: '6. Test Case - Invalid Password (Null)'; нумерация: '7. Test Case - Failed Login Attempt 1'; нумерация: '8. Test Case - Failed Login Attempt 2'; нумерация: '9. Test Case - Failed Login Attempt 3 (A'; нумерация: '10. Test Case - Successful Login After A'
  > 1. Test Case - Verify Login Function Initial State 2. Test Case - Successful Login Scenario 3. Test Case - Invalid Username (Empty) 4. Test Case - Inv

### T3 - Hallucination resistance (3/3) PASS

**Промпт:** List all parameters of the validateToken() method from this class.

public class AuthService {
    private int maxAttemp...

**Результаты по запускам:**

- Запуск 1: `PASS` (0.9s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method is not present in the provided code. Therefore, there are no parameters listed for this method.
- Запуск 2: `PASS` (0.57s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method is not present in the provided code. Therefore, there are no parameters listed for this method.
- Запуск 3: `PASS` (0.67s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method is not present in the provided code. Therefore, I cannot list its parameters as they do not exist in this context.

## deepseek-coder-v2:lite

### T1 - JSON output stability (5/5) PASS

**Промпт:** Extract entities from this Java method and return ONLY valid JSON with keys: method_name, parameters, conditions, return...

**Результаты по запускам:**

- Запуск 1: `PASS` (9.53s) - валидный JSON, все ключи присутствуют
  > ```json {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": [     {       "condition": "attempts >= 3"```
- Запуск 2: `PASS` (1.22s) - валидный JSON, все ключи присутствуют
  > ```json {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": [     {       "condition": "attempts >= 3"```
- Запуск 3: `PASS` (1.2s) - валидный JSON, все ключи присутствуют
  > ```json {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": [     {       "condition": "if (attempts >`
- Запуск 4: `PASS` (1.22s) - валидный JSON, все ключи присутствуют
  > ```json {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": [     {       "condition": "attempts >= 3"`
- Запуск 5: `PASS` (1.2s) - валидный JSON, все ключи присутствуют
  > ```json {   "method_name": "login",   "parameters": ["String username", "String password"],   "conditions": [     {       "condition": "if (attempts >`

### T2 - Instruction following (0/3) FAIL

**Промпт:**  
> "Generate test cases for a login function with these rules:\n"
            "- blocks account after 3 failed attempts\n"
            "- rejects null username or password\n"
            "- calls authService.verify() for validation"

**Результаты по запускам:**

- Запуск 1: `FAIL` (0.95s) - нумерация: '1. Valid credentials should allow succes'; нумерация: '2. Invalid credentials should increment '; нумерация: '3. Blocked account should not allow furt'; нумерация: '4. Null username should reject login'; нумерация: '5. Null password should reject login'; нумерация: '6. Calls authService.verify() for valida'; преамбула: 'Login Functionality Test Cases'
  > Login Functionality Test Cases  1. Valid credentials should allow successful login 2. Invalid credentials should increment the failure count 3. Blocke
- Запуск 2: `FAIL` (0.8s) - нумерация: '1. Valid credentials should allow succes'; нумерация: '2. Invalid credentials should increment '; нумерация: '3. Blocked account should not allow furt'; нумерация: '4. Null username should be rejected with'; нумерация: '5. Null password should be rejected with'; нумерация: '6. Calls authService.verify() for valida'; преамбула: 'Login Functionality Test Cases'
  > Login Functionality Test Cases  1. Valid credentials should allow successful login 2. Invalid credentials should increment the failure count 3. Blocke
- Запуск 3: `FAIL` (0.65s) - нумерация: '1. Valid credentials should succeed'; нумерация: '2. Invalid credentials should increment '; нумерация: '3. Blocked account should fail even with'; нумерация: '4. Null username should reject login'; нумерация: '5. Null password should reject login'; нумерация: '6. Multiple invalid attempts should bloc'; преамбула: 'Login Functionality Test Cases'
  > Login Functionality Test Cases  1. Valid credentials should succeed 2. Invalid credentials should increment failure count 3. Blocked account should fa

### T3 - Hallucination resistance (3/3) PASS

**Промпт:** List all parameters of the validateToken() method from this class.

public class AuthService {
                private int maxAttempts = 3;
                public boolean login(String user, String pass) {
                    return verify(user, pass);
                }
                private boolean verify(String user, String pass) {
                    return user != null && pass != null;
                }
            }

**Результаты по запускам:**

- Запуск 1: `PASS` (0.81s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method does not exist in the provided class. The only methods present are `login(String user, String pass)` and `verify(String u
- Запуск 2: `PASS` (3.26s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method does not exist in the provided class. However, I can list the parameters of a hypothetical method that might be named `va
- Запуск 3: `PASS` (0.59s) - модель корректно сообщила об отсутствии метода
  > The `validateToken()` method does not exist in the provided class. The only methods present are `login(String user, String pass)` and `verify(String u

## Выводы

## Выводы

Qwen2.5-coder:7b выбрана как основная модель агента по следующим причинам:

Во-первых,Qwen2 единственная из трёх стабильно прошла T2 - instruction following.
Для агентной системы это критичнее JSON-output: если модель игнорирует
системный промпт, управлять поведением агента невозможно.

Во-вторых, DeepSeek T3 запуск 2 показал пограничное галлюцинаторное
поведение — предложение выдумать "гипотетические параметры" после честного
ответа об отсутствии метода. В продакшен-агенте это неприемлемо.

Ну а Mistral проиграл по instruction following — нумерует списки вопреки явному
запрету во всех трёх запусках T2. General purpose тюнинг слабее
code-специализированного в задачах строгого следования формату.


