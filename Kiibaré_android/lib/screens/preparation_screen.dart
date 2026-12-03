// Ecran « Preparation » : un element par ecran.
//   - jamais de reponse preselectionnee ;
//   - retour et correction autorises ;
//   - la progression est affichee ;
//   - reponses conservees si l usager change de langue en cours de session.

import 'package:flutter/material.dart';

import '../core/audio_service.dart';
import '../core/contenu.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/composants.dart';

class PreparationScreen extends StatefulWidget {
  const PreparationScreen({super.key, required this.fiche, required this.session});

  final Fiche fiche;
  final Session session;

  @override
  State<PreparationScreen> createState() => _PreparationScreenState();
}

class _PreparationScreenState extends State<PreparationScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _lireQuestion());
  }

  Future<void> _lireQuestion() async {
    final etape = widget.fiche.etapes[widget.session.index];
    final bloc = etape.questionDe(widget.session.langue);
    if (bloc != null) await ServiceAudio.instance.jouer(bloc.audio);
  }

  void _changerLangue(String langue) {
    setState(() {
      widget.session.langue = langue;
    });
    _lireQuestion();
  }

  Future<void> _repondre(bool present) async {
    final etape = widget.fiche.etapes[widget.session.index];
    widget.session.repondre(etape.id, present);
    final son = widget.fiche.son(present ? 'j_ai' : 'il_manque', widget.session.langue);
    if (son != null) {
      await ServiceAudio.instance.jouer(son.audio);
    }
    if (!mounted) return;
    final derniere = widget.session.index >= widget.fiche.etapes.length - 1;
    if (derniere) {
      Navigator.of(context).pushReplacementNamed('/resultat');
    } else {
      setState(() {
        widget.session.index = widget.session.index + 1;
      });
      _lireQuestion();
    }
  }

  void _retour() {
    if (widget.session.index > 0) {
      setState(() {
        widget.session.index = widget.session.index - 1;
      });
      _lireQuestion();
    } else {
      Navigator.of(context).pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final fiche = widget.fiche;
    final session = widget.session;
    final langue = session.langue;
    final index = session.index.clamp(0, fiche.etapes.length - 1);
    final etape = fiche.etapes[index];
    final question = etape.questionDe(langue);
    final reponse = session.reponseDe(etape.id);

    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          tooltip: 'Retour',
          icon: const Icon(Icons.arrow_back),
          onPressed: _retour,
        ),
        title: Text('Préparation ${index + 1} / ${fiche.etapes.length}'),
        actions: [
          SelecteurLangue(langue: langue, surChangement: _changerLangue),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(6),
              child: LinearProgressIndicator(
                value: (index + 1) / fiche.etapes.length,
                minHeight: 10,
                backgroundColor: const Color(0xFFE0E0E0),
                color: Palette.succes,
              ),
            ),
            const SizedBox(height: 24),
            Center(child: Pictogramme(chemin: etape.pictogramme, taille: 140)),
            const SizedBox(height: 22),
            Semantics(
              header: true,
              child: Text(
                question?.texte ?? etape.libelle(langue),
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 25, fontWeight: FontWeight.w700),
              ),
            ),
            const SizedBox(height: 18),
            BoutonSecondaire(
              libelle: 'Réécouter',
              icone: Icons.volume_up,
              onPressed: _lireQuestion,
              semantique: 'Réécouter la question',
            ),
            const SizedBox(height: 26),
            BoutonPrincipal(
              libelle: 'Je l’ai',
              icone: Icons.check_circle_outline,
              couleur: Palette.succes,
              onPressed: () => _repondre(true),
              semantique: 'Je l’ai : je possède cet élément',
            ),
            const SizedBox(height: 14),
            BoutonPrincipal(
              libelle: 'Il me manque',
              icone: Icons.cancel_outlined,
              couleur: Palette.erreur,
              onPressed: () => _repondre(false),
              semantique: 'Il me manque : je ne possède pas cet élément',
            ),
            if (reponse != null) ...[
              const SizedBox(height: 18),
              Text(
                reponse
                    ? 'Réponse enregistrée : « Je l’ai ». Vous pouvez revenir en arrière pour la corriger.'
                    : 'Réponse enregistrée : « Il me manque ». Vous pouvez revenir en arrière pour la corriger.',
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 15, color: Palette.texteDoux),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
