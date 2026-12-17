import 'package:flutter/material.dart';

void main() => runApp(const CrashLinkApp());

class CrashLinkApp extends StatelessWidget {
  const CrashLinkApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'CrashLink',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF0B1F3A)),
        useMaterial3: true,
      ),
      home: const HomeScreen(),
    );
  }
}

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Row(
          children: [
            Text('CrashLink'),
            SizedBox(width: 8),
            Chip(
              label: Text('DEMO', style: TextStyle(fontSize: 11)),
              backgroundColor: Colors.amber,
            ),
          ],
        ),
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Card(
              child: ListTile(
                leading: Icon(Icons.sensors, color: Colors.green),
                title: Text('Crash detection is ON'),
                subtitle: Text('Monitoring accelerometer, gyroscope and GPS'),
              ),
            ),
            const SizedBox(height: 16),
            ElevatedButton.icon(
              onPressed: () {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Demo crash simulation coming in Phase 3')),
                );
              },
              icon: const Icon(Icons.warning_amber_rounded),
              label: const Text('Simulate Crash (Demo)'),
            ),
            const SizedBox(height: 12),
            const Text(
              'Demo/test only. Not a substitute for emergency services.',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: Colors.grey),
            ),
          ],
        ),
      ),
    );
  }
}