To run:- 

1. cd "C:\Users\Admin\Desktop\CDAC_Projects\API (RBAC)"
2. uvicorn main:app --reload

List of API
1. POST - Register (/register)
->FORMAT:-  BODY>RAW
    {
    "username": "teacher1",
    "password": "abc",
    "role": "teacher"
    }
2. POST - Login (/login)
->FORMAT:-  BODY>RAW
    {
     "username": "teacher1", 
     "password": "abc"
    }   
3. GET - See all Users(/users)

4. POST - Create courses ONLY TEACHER CAN (/courses)
->FORMAT:-  BODY>RAW
    {
    "username": "teacher1",
    "password": "abc",
    "title": "Math 101"
    }
5. GET - View all courses EVERYONE (/courses)

6. PUT - Edit courses ONLY TEACHER (/courses/course_id)
->FORMAT:-  BODY>RAW
    {
    "username": "teacher1",
    "password": "abc",
    "title": "Math 101 (revised)"
    }
7. DELETE - Delete Course or Course content ONLY TEACHER (/course/course_id)
->FORMAT:-  BODY>RAW
    {
    "username": "teacher1",
    "password": "abc"
    }