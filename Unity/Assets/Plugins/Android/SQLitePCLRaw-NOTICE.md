# SQLitePCLRaw Android native library

`SQLitePCLRaw.e_sqlite3.2.1.2.aar` contains the unmodified native libraries from
`SQLitePCLRaw.lib.e_sqlite3.android` version `2.1.2`, matching the existing
SQLitePCLRaw managed packages in this project. A minimal AndroidManifest.xml is
added to wrap the JNI libraries as a Unity/Gradle Android library.

Source package: https://www.nuget.org/packages/SQLitePCLRaw.lib.e_sqlite3.android/2.1.2

Archive entry: `lib/net6.0-android31.0/SQLitePCLRaw.lib.e_sqlite3.android.aar`.

Project and license: https://github.com/ericsink/SQLitePCL.raw (Apache-2.0),
see `SQLitePCLRaw-LICENSE.txt`.
The SQLite engine itself is in the public domain.

Unity's restored .NET Standard dependency group includes desktop native libraries
but does not bring in the Android native package. This AAR supplies Android JNI
libraries to the APK without adding Xamarin/.NET Android managed assemblies.
