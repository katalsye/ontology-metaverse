using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

// Explicit command-line entry point. Normal builds never enable PAPER_EVALUATION.
public static class PaperAndroidBuild
{
    public static void Build()
    {
        int exitCode = 1;
        string oldName = PlayerSettings.productName;
        bool oldKeystore = PlayerSettings.Android.useCustomKeystore;
        bool oldBundle = EditorUserBuildSettings.buildAppBundle;
        try
        {
            var args = Environment.GetCommandLineArgs();
            int outputIndex = Array.IndexOf(args, "-paperApkOutput");
            if (outputIndex < 0 || outputIndex + 1 >= args.Length)
                throw new ArgumentException("-paperApkOutput is required");
            string output = Path.GetFullPath(args[outputIndex + 1]);
            if (File.Exists(output)) throw new IOException("Choose a new APK output path");
            var config = AssetDatabase.LoadAssetAtPath<AuthConfig>("Assets/02_Scripts/Config/AuthConfig.asset");
            if (config == null || string.IsNullOrWhiteSpace(config.webClientId))
                throw new InvalidOperationException("Local AuthConfig with web client ID is required");
            var scenes = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).ToArray();
            if (scenes.Length == 0 || !scenes[0].EndsWith("BootScene.unity"))
                throw new InvalidOperationException("BootScene must be the first build scene");
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            PlayerSettings.productName = "마인드룸 논문검증";
            PlayerSettings.Android.useCustomKeystore = false;
            EditorUserBuildSettings.buildAppBundle = false;
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions {
                scenes = scenes, locationPathName = output, target = BuildTarget.Android,
                options = BuildOptions.Development,
                extraScriptingDefines = new[] { "PAPER_EVALUATION" }
            });
            Debug.Log($"[PaperBuild] result={report.summary.result}, errors={report.summary.totalErrors}, bytes={report.summary.totalSize}");
            exitCode = report.summary.result == BuildResult.Succeeded ? 0 : 1;
        }
        catch (Exception ex) { Debug.LogException(ex); }
        finally
        {
            PlayerSettings.productName = oldName;
            PlayerSettings.Android.useCustomKeystore = oldKeystore;
            EditorUserBuildSettings.buildAppBundle = oldBundle;
        }
        EditorApplication.Exit(exitCode);
    }
}
