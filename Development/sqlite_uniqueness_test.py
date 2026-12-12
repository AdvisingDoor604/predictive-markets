import sqlite3
import unittest

from sqlite_uniqueness import inspect, RULES


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("create table data_table(id text,name text,projectId text)")
        fields={}
        for title,keys,status in RULES:
            fields.setdefault(title,set()).update(keys)
            if status: fields[title].add("status")
        for name,cols in fields.items():
            self.db.execute("insert into data_table values(?,?,?)",(name,name,"project"))
            self.db.execute(f'create table "data_table_user_{name}" ({",".join(cols)})')
        self.db.commit()

    def test_idempotent_and_scoped(self):
        with self.assertRaises(ValueError): inspect(self.db,"other",True)
        self.assertTrue(all(r["state"]=="absent" for r in inspect(self.db,"project")))
        self.assertTrue(all(r["state"]=="created" for r in inspect(self.db,"project",True)))
        self.assertTrue(all(r["state"]=="present" for r in inspect(self.db,"project",True)))
        sql="insert into data_table_user_Predictions(forecastId,roundId,questionId,role) values(?,?,?,?)"
        self.db.execute(sql,("one","r","P01","Critical"))
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute(sql,("alias","r","P01","Critical"))
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute(sql,("one","r","P02","Critical"))
        sql="insert into data_table_user_Outcomes(questionId,status) values('P01',?)"
        for status in ["unresolved","unresolved","verified"]:
            self.db.execute(sql,(status,))
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute(sql,("verified",))

    def test_preexisting_conflict_rolls_back_all_ddl(self):
        self.db.executemany("insert into data_table_user_Companies values(?)",[("Same",),("Same",)])
        self.db.commit()
        with self.assertRaisesRegex(ValueError,"Companies has duplicate"): inspect(self.db,"project",True)
        self.assertEqual(self.db.execute("select count(*) from data_table_user_Companies").fetchone()[0],2)
        self.assertEqual(self.db.execute("select count(*) from sqlite_master where type='index'").fetchone()[0],0)
