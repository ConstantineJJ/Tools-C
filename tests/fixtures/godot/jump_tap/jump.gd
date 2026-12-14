extends CharacterBody2D

func _physics_process(_delta: float) -> void:
	if Input.is_action_just_pressed("jump"):
		velocity.y = -400
