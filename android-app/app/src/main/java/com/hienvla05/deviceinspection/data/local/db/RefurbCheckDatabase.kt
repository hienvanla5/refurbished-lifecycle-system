package com.hienvla05.deviceinspection.data.local.db

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(
    entities = [
        CachedCriteriaEntity::class,
        CachedPartEntity::class,
        InspectionDraftEntity::class,
        DraftDetailEntity::class,
    ],
    version = 1,
    exportSchema = false,
)
abstract class RefurbCheckDatabase : RoomDatabase() {

    abstract fun catalogDao(): CatalogDao

    abstract fun inspectionDraftDao(): InspectionDraftDao

    companion object {
        private const val DATABASE_NAME = "refurbcheck_local.db"

        @Volatile
        private var instance: RefurbCheckDatabase? = null

        fun getInstance(context: Context): RefurbCheckDatabase {
            return instance ?: synchronized(this) {
                instance ?: Room.databaseBuilder(
                    context.applicationContext,
                    RefurbCheckDatabase::class.java,
                    DATABASE_NAME,
                )
                    .fallbackToDestructiveMigration(dropAllTables = true)
                    .build()
                    .also { instance = it }
            }
        }
    }
}
